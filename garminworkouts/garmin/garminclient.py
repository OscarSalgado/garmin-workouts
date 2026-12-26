import logging
from datetime import date, datetime, timedelta
from typing import Any

from garminworkouts.garmin.garminworkout import GarminWorkout
from garminworkouts.models.event import Event
from garminworkouts.models.note import Note
from garminworkouts.models.settings import settings
from garminworkouts.models.workout import Workout

logger = logging.getLogger(__name__)


class GarminClient(GarminWorkout):
    @staticmethod
    def _calendar_months(start: date, end: date) -> list[tuple[int, int]]:
        """(year, 0-based month) pairs for every month overlapping [start, end]."""
        months: list[tuple[int, int]] = []
        year, month = start.year, start.month
        while (year, month) <= (end.year, end.month):
            months.append((year, month - 1))
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
        return months

    def get_calendar(self, date, days=7) -> tuple[list[str], dict]:
        updateable_elements: list[str] = []
        note_elements: dict = {}
        date_plus_days: datetime = date + timedelta(days=days)
        window_start = (date.replace(day=1) - timedelta(days=1)).replace(day=1)
        seen_ids: set = set()

        for year, month in self._calendar_months(window_start, date_plus_days):
            url: str = f"{GarminClient._CALENDAR_SERVICE_ENDPOINT}/year/{year}/month/{month}"
            for item in self.get(url).json().get('calendarItems') or []:
                item_type: Any = item.get('itemType')
                key = (item_type, item.get('id'))
                if item.get('id') is not None:
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                item_date = datetime.strptime(item.get('date'), '%Y-%m-%d').date()

                if item_type == 'workout':
                    self.workout_update(date, updateable_elements, date_plus_days, item, item_date)
                elif item_type == 'note':
                    self.note_update(date, note_elements, date_plus_days, item, item_date)

        return updateable_elements, note_elements

    def note_update(self, date, note_elements, date_plus_days, item, item_date) -> None:
        if item_date < date:
            logger.info("Deleting note '%s'", item.get('title'))
            if item.get('trainingPlanId'):
                self.delete_training_plan_note(item.get('trainingPlanId'), item.get('id'))
            else:
                self.delete_note(note_id=item.get('id'))
        elif item_date < date_plus_days:
            if item.get('trainingPlanId'):
                payload = self.get_note(trainingplan=True, note_id=item.get('id')).json()
            else:
                payload = self.get_note(trainingplan=False, note_id=item.get('id')).json()
            note_elements[payload.get('noteName')] = payload

    def workout_update(self, date, updateable_elements, date_plus_days, item, item_date) -> None:
        if item_date < date:
            logger.info("Deleting workout '%s'", item.get('title'))
            if item.get('trainingPlanId'):
                self.delete_training_plan_workout(item.get('trainingPlanId'), item.get('id'))
            else:
                self.delete_workout(item.get('workoutId'))
        elif item_date < date_plus_days:
            updateable_elements.append(item.get('title'))

    def trainingplan_reset(self, args) -> None:
        workouts, _, _, plan = settings(args)
        library: list[dict] = list(self.list_workouts())  # one pagination of the whole library for both passes
        existing_workouts_by_name: dict = {Workout.extract_workout_name(w): w for w in library}
        deleted_ids: set = set()
        for workout in workouts:
            workout_name: str = workout.get_workout_name()
            existing_workout: dict | None = existing_workouts_by_name.get(workout_name)
            description: str | None = existing_workout.get('description') if existing_workout else None
            if description and plan in description:
                workout_id: str = Workout.extract_workout_id(existing_workout)
                if workout_id is not None and workout_id in deleted_ids:
                    continue  # several plan files can resolve to the same library workout
                logger.info("Deleting workout '%s'", workout_name)
                self.delete_workout(workout_id)
                deleted_ids.add(workout_id)
        for workout in library:
            workout_id = Workout.extract_workout_id(workout)
            if workout_id is not None and workout_id in deleted_ids:
                continue  # the second pass used to re-list the library, where this workout no longer existed
            description = Workout.extract_workout_description(workout)
            if description and args.trainingplan in description:
                logger.info("Deleting workout '%s'", Workout.extract_workout_name(workout))
                self.delete_workout(workout_id)

    def update_workouts(self, ue, workouts: list[Workout], plan: str, library: list[dict] | None = None) -> None:
        workouts_by_name: dict[str, Workout] = {w.get_workout_name(): w for w in workouts}

        if library is None:
            library = list(self.list_workouts())
        existing_workouts_by_name: dict = {Workout.extract_workout_name(w): w for w in library}
        c: int = 0

        for wname in ue:
            existing_workout: dict | None = existing_workouts_by_name.get(wname)
            description: dict | None = existing_workout.get('description') if existing_workout else None
            if description and plan in description:
                workout_id: str = Workout.extract_workout_id(existing_workout)
                workout_owner_id: str = Workout.extract_workout_owner_id(existing_workout)
                workout_author: dict = Workout.extract_workout_author(existing_workout)
                try:
                    workout: Workout = workouts_by_name[wname]
                    payload: dict = workout.create_workout(workout_id, workout_owner_id, workout_author)
                    logger.info("Updating workout '%s'", wname)
                    self.update_workout(workout_id, payload)
                    c += 1
                except KeyError:
                    logger.info("Deleting workout '%s'", wname)
                    self.delete_workout(workout_id)

        for workout in workouts:
            day_d, *_ = workout.get_workout_date()
            if date.today() <= day_d < date.today() + timedelta(weeks=2):
                workout_name: str = workout.get_workout_name()
                existing_workout = existing_workouts_by_name.get(workout_name)
                if not existing_workout:
                    payload = workout.create_workout()
                    logger.info("Creating workout '%s'", workout_name)
                    workout_id = Workout.extract_workout_id(self.save_workout(payload))
                    self.schedule_workout(workout_id, day_d.isoformat())
                    c += 1
        if c == 0:
            logger.info('No workouts to update')

    def update_notes(self, ne, notes: list[Note], plan: str) -> None:
        for note in notes:
            day_d, _, _ = note.get_note_date()
            if date.today() <= day_d < date.today() + timedelta(weeks=2):
                note_name: str = note.get_note_name()
                existing_note: dict | None = ne.get(note_name)
                if not existing_note:
                    payload: dict = note.create_note(date=day_d.isoformat())
                    logger.info("Creating note '%s'", note_name)
                    self.save_note(note=payload)
                else:
                    logger.info("Updating note '%s'", note_name)
                    note_id: str | None = existing_note.get('id')
                    payload = note.create_note(id=note_id, date=day_d.isoformat())
                    if existing_note.get('trainingPlanId'):
                        payload['trainingPlanId'] = existing_note['trainingPlanId']
                    self.update_note(note_id=note_id, trainingplan=bool(existing_note.get('trainingPlanId')),
                                     note=payload)

    def update_events(self, events, library: list[dict] | None = None) -> None:
        c: int = 0
        if library is None:
            library = list(self.list_workouts())
        existing_events_by_name: dict = {Event.extract_event_name(w): w for w in self.list_events()}
        existing_workouts_by_name: dict = {Workout.extract_workout_name(w): w for w in library}

        for event in events:
            if event.date >= date.today():
                existing_event: dict | None = existing_events_by_name.get(event.name)
                existing_workout: dict | None = existing_workouts_by_name.get(event.name)
                workout_id: str | None = Workout.extract_workout_id(existing_workout) if existing_workout else None

                if existing_event:
                    if event.date < date.today() + timedelta(weeks=1):
                        event_id: str = Event.extract_event_id(existing_event)
                        payload: dict = event.create_event(event_id, workout_id)
                        logger.info("Updating event '%s'", event.name)
                        self.update_event(event_id, payload)
                        c += 1
                else:
                    payload = event.create_event(workout_id=workout_id)
                    logger.info("Creating event '%s'", event.name)
                    self.save_event(payload)
                    c += 1
        if c == 0:
            logger.info('No events to update')

import json
import logging
import math
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

from garminworkouts.models.date import get_date
from garminworkouts.models.duration import Duration
from garminworkouts.models.fields import (
    _AUTHOR,
    _AVG_SPEED,
    _CATEGORY,
    _CHILD_STEP_ID,
    _CONDITION_TYPE_KEY,
    _DATE,
    _DESCRIPTION,
    _DURATION,
    _END_CONDITION,
    _END_CONDITION_VALUE,
    _ESTIMATED_DISTANCE,
    _ESTIMATED_DURATION,
    _EXERCISE_NAME,
    _ITERATIONS,
    _NAME,
    _PREFERRED_END_CONDITION_UNIT,
    _REPEAT,
    _REPEAT_DURATION,
    _REPEAT_GROUP,
    _SECONDARY,
    _SPORT,
    _STEP_ORDER,
    _STEP_TYPE,
    _STEPS,
    _SUBSPORT,
    _TARGET,
    _TYPE,
    _WEIGHT,
    _WORKOUT_ID,
    _WORKOUT_NAME,
    _WORKOUT_ORDER,
    _WORKOUT_OWNER_ID,
    _WORKOUT_SEGMENTS,
    _WORKOUT_SPORT_TYPE,
    _WORKOUT_STEPS,
    _WORKOUT_SUBSPORT_TYPE,
    _WORKOUT_TARGET_KEY,
    get_end_condition,
    get_estimate,
    get_pool,
    get_sport_type,
    get_step_type,
    get_target_type,
)
from garminworkouts.models.pace import Pace
from garminworkouts.models.power import Power
from garminworkouts.models.target import Target
from garminworkouts.models.workoutstep import WorkoutStep
from garminworkouts.utils.functional import filter_empty, flatten
from garminworkouts.utils.math import (
    intensity_factor,
    normalized_power,
    training_stress_score,
)

logger = logging.getLogger(__name__)


@lru_cache(maxsize=256)
def _hr_zone_values(fmin: float, fmax: float, flt: float) -> tuple[tuple[float, ...], tuple[int, ...]]:
    """HR zone boundaries (as fractions of reserve and in bpm) for the given thresholds.

    Memoised on the numeric inputs, so it cannot go stale when a workout's thresholds change.
    """
    denominator = fmax - fmin
    flt_target = 0.0 if denominator == 0 else (flt - fmin) / denominator
    zones = (0.46, 0.6, 0.7, 0.8, flt_target, 1.0, 1.1)
    return zones, tuple(int(fmin + zone * (fmax - fmin)) for zone in zones)


class Workout:
    def __init__(
        self,
        config: Any = [],
        target: Any = [],
        vVO2: Pace = Pace('5:00'),
        fmin: int | None = None,
        rfmax=200,
        rflt=185,
        rFTP=Power('400w'),
        cfmax=200,
        cflt=185,
        cFTP=Power('200w'),
        sfmax=185,
        sflt=167,
        plan='',
        race=None,
    ) -> None:

        # If fmin wasn't provided, prefer the project `account.get_athlete_config()['fmin']` value
        # when available so defaults match user/environment settings used by
        # the test-suite. Fall back to 60 if `account` is not importable.
        if fmin is None:
            try:
                import account

                fmin = int(account.get_athlete_config()['fmin'])
            except Exception:
                fmin = 60

        self.config: Any = config
        self.sport_type = config.get(_SPORT, '').lower() if config else ''
        self.subsport = config.get(_SUBSPORT) if config else None
        self.date = config.get(_DATE) if config else None
        flatten_steps = flatten(config.get(_STEPS, [])) if config else []

        self.target: Any = target
        self.vVO2: Pace = vVO2
        self.fmin: int = fmin  # type: ignore
        self.rfmax: int = rfmax
        self.rflt: int = rflt
        self.rFTP: Power = rFTP
        self.cfmax: int = cfmax
        self.cflt: int = cflt
        self.cFTP: Power = cFTP
        self.sfmax: int = sfmax
        self.sflt: int = sflt
        self.plan: str = plan
        self.race: date | None = race
        self.duration = timedelta(seconds=0)
        self.sec = 0
        self.mileage = 0
        self.tss = 0
        self.ratio = 0
        self.norm_pwr = 0
        self.int_fct = 0
        if self.sport_type == 'running':
            self.running_values(flatten_steps)
        elif self.sport_type == 'cycling':
            self.cycling_values(flatten_steps)
        elif self.sport_type == 'swimming':
            self.swimming_values(flatten_steps)
        else:
            self.cardio_values(flatten_steps)

        if bool(config) and self.mileage == 0 and self.sec == 0 and self.reps == 0:
            raise ValueError('Null workout')

    def zones(self) -> None:
        zones, hr_zones, _ = self.hr_zones()
        logger.info('::Heart Rate Zones::')
        logger.info("fmin: %s flt: %s fmax: %s", self.fmin, self.get_flt(), self.get_fmax())
        for i, zone in enumerate(zones):
            logger.info(" Zone %d: %s - %s", i, hr_zones[i], hr_zones[i + 1] if i + 1 < len(hr_zones) else 'max')

        zones, rpower_zones, cpower_zones, _ = Power.power_zones(self.rFTP, self.cFTP)
        logger.info('::Running Power Zones::')
        for i, zone in enumerate(rpower_zones):
            logger.info(" Zone %d: %s - %s w", i, zone, rpower_zones[i + 1] if i + 1 < len(rpower_zones) else 'max')

        logger.info('::Cycling Power Zones::')
        for i, zone in enumerate(cpower_zones):
            logger.info(" Zone %d: %s - %s w", i, zone, cpower_zones[i + 1] if i + 1 < len(cpower_zones) else 'max')

    def get_workout_name(self) -> str:
        name = self.config.get(_NAME, '')
        description = self.config.get(_DESCRIPTION, ''
                                      ).replace("W1-", "").replace("W2-", "").replace("W3-", "").replace(" + ", "+")
        if '_' not in name:
            return name
        if self.plan and description and len(description) < 25 and '\n' not in description:
            return f"{name}-{description}"
        if len(description) >= 25:
            return f"{name}-{description.split(' ')[0]}"
        return name

    def get_workout_date(self) -> tuple[date, int, int]:
        return get_date(self.config.get(_NAME, ''), self.race, self.date)

    def running_values(self, flatten_steps) -> None:
        sec, meters = map(sum, zip(*(self.extract_step_duration(step) for step in flatten_steps)))

        self.ratio = round(meters / sec / self.vVO2.to_pace() * 100, 2) if sec else 0
        self.sec = sec
        self.duration = timedelta(seconds=sec)
        self.mileage = round(meters / 1000, 2)
        self.reps = 0
        self.tss = round(sec / 3600 * (self.ratio) ** 2 / 100, 0)
        self.pace = self.sec / self.mileage if self.mileage else 0

    def cycling_values(self, flatten_steps) -> None:
        sec: float = 0
        meters = 0
        duration_secs = 0
        duration_meters = 0
        seconds: float = 0
        xs: list[float] = []

        cFTP_power: float = float(self.cFTP.power[:-1])

        for step in flatten_steps:
            duration_secs, duration_meters = self.extract_step_duration(step)
            sec += duration_secs
            meters += duration_meters

        self.sec = sec
        self.duration = timedelta(seconds=sec)
        self.mileage: float = round(meters/1000, 2)
        self.reps = 0
        try:
            self.norm_pwr: float = float(normalized_power(xs))
        except ValueError:
            self.norm_pwr = float(0)

        self.int_fct = float(intensity_factor(self.norm_pwr, cFTP_power))
        self.tss = float(training_stress_score(seconds, self.norm_pwr, cFTP_power))

    def swimming_values(self, flatten_steps) -> None:
        sec, meters = map(sum, zip(*(self.extract_step_duration(step) for step in flatten_steps)))

        self.sec = sec
        self.duration = timedelta(seconds=sec)
        self.mileage = round(meters / 1000, 2)
        self.reps = 0

    def cardio_values(self, flatten_steps) -> None:
        sec = sum(WorkoutStep._end_condition_value(step)
                  for step in flatten_steps if WorkoutStep._end_condition_key(
                      WorkoutStep._end_condition(step)) == 'time')
        reps = sum(WorkoutStep._end_condition_value(step)
                   for step in flatten_steps if WorkoutStep._end_condition_key
                   (WorkoutStep._end_condition(step)) == 'reps')

        self.ratio = 0
        self.sec = sec
        self.duration = timedelta(seconds=sec)
        self.mileage = 0
        self.reps = len(flatten_steps) if sec == 0 and reps == 0 else reps

    def update_durations(self, substep, duration_secs, interval, recovery, rest, warmup, cooldown, other):
        duration_map = {
            'interval': interval,
            'recovery': recovery,
            'rest': rest,
            'warmup': warmup,
            'cooldown': cooldown,
            'other': other,
            'run': interval
        }

        duration_map[substep.get('type', 'other')] += duration_secs

        return (
            duration_map['interval'],
            duration_map['recovery'],
            duration_map['rest'],
            duration_map['warmup'],
            duration_map['cooldown'],
            duration_map['other']
        )

    @staticmethod
    def replace_string_in_file(file_path: str, search_string: str, replace_string: str) -> None:
        if file_path is None:
            return
        with open(file_path, 'r') as file:
            file_data = file.read()

        new_data = file_data.replace(search_string, replace_string)

        with open(file_path, 'w') as file:
            file.write(new_data)

    def extract_step_duration(self, step) -> tuple[float, float]:
        end_condition = WorkoutStep._end_condition(step)
        key = WorkoutStep._end_condition_key(end_condition)
        duration = WorkoutStep._end_condition_value(step)

        if key == 'time':
            duration_secs = duration
            duration_meters = round(duration_secs * self.equivalent_pace(step)
                                    ) if self.config.get('sport') == 'running' else 0
        elif key == 'distance':
            duration_meters = duration
            if self.config.get('sport') == 'running':
                duration_secs = min(round(duration_meters / self.equivalent_pace(step)), 24 * 60 * 60
                                    ) if self.equivalent_pace(step) else 0
            else:
                duration_secs = 0
        else:
            duration_secs = 0
            duration_meters = 0
        return duration_secs, duration_meters

    def equivalent_intensity(self, step) -> float:
        t2: float = 0.0
        t1: float = 0.0

        target = self.extract_target(step)
        target_type: str = self.extract_target_type(target)

        if target_type in ['speed.zone', 'pace.zone']:
            t1 = self._target_value(step, 'min')/self.vVO2.to_pace()
            t2 = self._target_value(step, 'max')/self.vVO2.to_pace()
        elif target_type == 'heart.rate.zone':
            fmax = self.get_fmax()
            if 'zone' in target:
                _, hr_zones, _ = self.hr_zones()
                z = int(target.get('zone'))
                t1 = (hr_zones[z] - self.fmin)/(fmax-self.fmin)
                t2 = (hr_zones[z+1] - self.fmin)/(fmax-self.fmin)
            else:
                t1 = (self._target_value(step, 'min') - self.fmin)/(fmax-self.fmin)
                t2 = (self._target_value(step, 'max') - self.fmin)/(fmax-self.fmin)
        elif target_type == 'power.zone':
            if 'zone' in target:
                zones, _, _, _ = Power.power_zones(self.rFTP, self.cFTP)
                z = int(target.get('zone'))

                t1 = zones[z] * 0.825
                t2 = zones[z+1] * 0.825
            else:
                t1 = float(target.get('min', 0)) * 0.825
                t2 = float(target.get('max', 0)) * 0.825
        else:
            t1 = t2 = 0.0

        return min(t1, t2) + 0.5 * (max(t1, t2) - min(t1, t2))

    def equivalent_pace(self, step) -> float:
        t2: float = 0.0
        t1: float = 0.0

        target = self.extract_target(step)
        target_type: str = self.extract_target_type(target)

        if target_type in ['speed.zone', 'pace.zone']:
            t1 = self._target_value(step, 'min')
            t2 = self._target_value(step, 'max')
        elif target_type == 'heart.rate.zone':
            if 'zone' in target:
                _, hr_zones, _ = self.hr_zones()
                z = int(target.get('zone'))
                t1 = self.convert_HR_to_pace(hr_zones[z])
                t2 = self.convert_HR_to_pace(hr_zones[z + 1])
            else:
                t1 = self.convert_HR_to_pace(self._target_value(step, 'min'))
                t2 = self.convert_HR_to_pace(self._target_value(step, 'max'))
        else:
            t1 = t2 = 0.0

        return min(t1, t2) + 0.5 * (max(t1, t2) - min(t1, t2))

    def extract_target(self, step):
        target = step.get(_TARGET)
        if isinstance(target, str):
            target = self.target.get(target)
        if not target:
            target_i, _ = self.extract_target_diff(step[_TARGET])
            target = self.target.get(target_i)
        return target

    def extract_target_type(self, step) -> str:
        if isinstance(step, dict):
            return step.get(_TYPE, '')
        else:
            target, _ = self.extract_target_diff(step)
            return self.target[target].get(_TYPE, '')

    def extract_target_value(self, step, key) -> tuple[str, str | Any]:
        target_type: str = self.extract_target_type(step)
        target_value = ''
        if isinstance(step, dict):
            target = step
            d = 0
        else:
            target, d = self.extract_target_diff(step)
            target = self.target[target]

        if key in target:
            target_value = target[key]
        elif 'zone' in target:
            z = int(target['zone'])
            if target_type == 'heart.rate.zone':
                zones, *_ = self.hr_zones()
                t: dict[str, float] = {'min': zones[z], 'max': zones[z + 1]}
                target_value = str(t[key])
            elif target_type == 'power.zone':
                zones, *_ = Power.power_zones(self.rFTP, self.cFTP)
                t = {'min': zones[z - 1], 'max': zones[z]}
                target_value = str(t[key])
        else:
            target_value = str(0)

        if d != 0:
            target_value = str(self.target_variations(step, target_type, key))  # type: ignore
        return target_type, target_value

    @staticmethod
    def extract_target_diff(target: str) -> tuple[str, int]:
        if '>' in target:
            d, target_i = map(str.strip, target.split('>'))
            d = -int(d)
        elif '<' in target:
            d, target_i = map(str.strip, target.split('<'))
            d = int(d)
        else:
            target_i: str = target.strip()
            d = 0
        return target_i, d

    @staticmethod
    def load_metrics(trainingplan_path: str) -> None:
        """Placeholder for loading/trainingplan metrics.

        Tests mock this function; provide a no-op implementation so the
        symbol exists for patching and invocation.
        """
        return

    def _target_value(self, step_config, val, secondary=False) -> float:
        target_i: str = step_config.get(_SECONDARY) if secondary else step_config.get(_TARGET)
        return self._get_target_value(target_i, val)

    def target_variations(self, target: str, target_type: str, val: str) -> float:
        tv: float = 0.0
        target, d = self.extract_target_diff(target)
        if target_type == 'pace.zone':
            tv = round(
                self.time_difference_pace(self._get_target_value(target, key=val), d) / self.vVO2.to_pace(), 2)
        elif target_type == 'heart.rate.zone':
            s: float = self.convert_targetHR_to_targetvVO2(self.convert_HR_to_targetHR(
                self._get_target_value(target, key=val))) * self.vVO2.to_pace()
            s = self.time_difference_pace(s, d)
            tv = round(self.convert_targetvVO2_to_targetHR(s / self.vVO2.to_pace()), 2)
        return tv

    def _get_target_value(self, target, key) -> float:
        target_type, target_value = self.extract_target_value(target, key)
        if target_type == 'heart.rate.zone':
            return self._get_hr_zone_value(target_value)
        elif target_type == 'speed.zone':
            return self._get_speed_zone_value(target_value)
        elif target_type == 'pace.zone':
            return self._get_pace_zone_value(target_value)
        elif target_type in ['power.zone', 'power.3s', 'power.10s']:
            return self._get_power_zone_value(target_type, target_value)
        else:
            return float(0)

    def _get_hr_zone_value(self, target_value) -> float:
        if float(target_value) > 20:
            return float(target_value)
        return float(self.convert_targetHR_to_HR(float(target_value)))

    def _get_speed_zone_value(self, target_value) -> float:
        return float(target_value)

    def _get_pace_zone_value(self, target_value) -> float:
        if self.sport_type == 'running':
            return float(self.convert_targetPace_to_pace(float(target_value)))
        else:
            return float(target_value)

    def _get_power_zone_value(self, target_type, target_value) -> float:
        if self.sport_type == 'running':
            return float(self.rFTP.power[:-1]) * float(target_value)
        elif self.sport_type == 'cycling':
            return float(self.cFTP.power[:-1]) * float(target_value)
        else:
            return float(target_value)

    def _target_type(self, step_config, secondary=False) -> dict:
        target: str = step_config.get(_SECONDARY) if secondary else step_config.get(_TARGET)
        if isinstance(target, dict):
            return get_target_type(target[_TYPE])
        target, _ = self.extract_target_diff(target)
        if not target or (target not in self.target):
            return get_target_type('no.target')
        else:
            return get_target_type(self.target[target][_TYPE])

    def hr_zones(self) -> tuple[list[float], list[int], list[dict]]:
        fmax = self.get_fmax()
        zones, hr_zones = _hr_zone_values(self.fmin, fmax, self.get_flt())

        data: list[dict] = [{
            "changeState": "CHANGED",
            "trainingMethod": "HR_RESERVE",
            "lactateThresholdHeartRateUsed": hr_zones[4],
            "maxHeartRateUsed": fmax,
            "restingHrAutoUpdateUsed": False,
            "sport": "DEFAULT",
            "zone1Floor": hr_zones[0],
            "zone2Floor": hr_zones[1],
            "zone3Floor": hr_zones[2],
            "zone4Floor": hr_zones[3],
            "zone5Floor": hr_zones[4]}]

        # Fresh lists on every call: the cached core is immutable, callers may mutate what they get.
        return list(zones), list(hr_zones), data

    def get_fmax(self) -> float:
        if self.sport_type == 'running':
            return self.rfmax
        elif self.sport_type == 'cycling':
            return self.cfmax
        elif self.sport_type == 'swimming':
            return self.sfmax
        else:
            return self.rfmax

    def get_flt(self) -> float:
        if self.sport_type == 'running':
            return self.rflt
        elif self.sport_type == 'cycling':
            return self.cflt
        elif self.sport_type == 'swimming':
            return self.sflt
        else:
            return self.rflt

    @staticmethod
    def convert_targetHR_to_targetvVO2(HR: float) -> float:
        # return 0.9607 * HR + 0.0846  # HR + 0.06
        return math.exp((HR - 1.00466) / 0.68725)

    @staticmethod
    def convert_targetvVO2_to_targetHR(vVO2: float) -> float:
        # return (vVO2 - 0.0846) / 0.9607  # vVO2 - 0.06
        return 0.68725 * math.log(vVO2) + 1.00466

    @staticmethod
    def time_difference_pace(s: float, d: int) -> float:
        return 1000.0/(1000.0/s + d)

    def convert_targetHR_to_HR(self, target_value: float) -> int:
        return int(self.fmin + target_value * (self.get_fmax()-self.fmin))

    def convert_HR_to_targetHR(self, HR: float) -> float:
        denominator = self.get_fmax() - self.fmin
        if denominator == 0:
            return 0.0  # Return 0 when fmax equals fmin to avoid ZeroDivisionError
        return (HR - self.fmin) / denominator

    def convert_HR_to_pace(self, HR) -> float:
        return self.convert_targetHR_to_targetvVO2(self.convert_HR_to_targetHR(HR)) * self.vVO2.to_pace()

    def convert_targetPace_to_pace(self, target_value: float) -> float:
        return target_value * self.vVO2.to_pace()

    def _generate_description(self) -> str | None:
        description: str = ''
        if self.sport_type == 'running':
            if self.plan == '' and _DESCRIPTION in self.config:
                description += self.config.get(_DESCRIPTION, '') + '. '
            if self.plan != '':
                description += 'Plan: ' + self.plan + '. '
            description += ('Estimated Duration: ' + str(self.duration) + '; '
                            + str(self.mileage).format('2:2f') + ' km. '
                            + str(timedelta(seconds=self.sec/self.mileage))[3:7]
                            + ' min/km - '
                            + str(round(self.ratio, 2)).format('2:2f') + '% vVO2. '
                            + 'rTSS: ' + str(self.tss).format('2:2f') + '. ')
        elif self.sport_type == 'cycling':
            if self.plan == '' and _DESCRIPTION in self.config:
                description += self.config.get(_DESCRIPTION, '') + '. '
            if self.plan != '':
                description += 'Plan: ' + self.plan + '. '
            description += 'FTP %d, TSS %d, NP %d, IF %.2f. ' % (
                float(self.cFTP.power[:-1]), self.tss, self.norm_pwr, self.int_fct)
        else:
            description = self.config.get(_DESCRIPTION, '') + '. '
            description += 'Plan: ' + self.plan + '. '
        if description:
            return description

    @staticmethod
    def extract_workout_id(workout) -> str:
        return workout.get(_WORKOUT_ID)

    @staticmethod
    def extract_workout_name(workout) -> str:
        return workout.get(_WORKOUT_NAME)

    @staticmethod
    def extract_workout_author(workout) -> dict:
        return workout.get('author')

    @staticmethod
    def extract_workout_description(workout) -> str:
        return workout.get(_DESCRIPTION)

    @staticmethod
    def extract_workout_owner_id(workout) -> str:
        return workout.get(_WORKOUT_OWNER_ID)

    @staticmethod
    def print_workout_json(workout) -> None:
        print(json.dumps(filter_empty(workout)))

    @staticmethod
    def print_workout_summary(workout) -> None:
        print(f"{Workout.extract_workout_id(workout)} "
              f"{Workout.extract_workout_name(workout):20} "
              f"{Workout.extract_workout_description(workout)}")

    def get_estimated_duration(self) -> dict[str, float | None]:
        estimatedSec = None
        estimatedMet = None

        if self.sec > 0 and self.sport_type == 'running':
            estimatedSec: float | None = self.sec

        if self.mileage > 0 and self.sport_type == 'running':
            estimatedMet: float | None = self.mileage * 1000

        return {
            _ESTIMATED_DURATION: estimatedSec,
            _ESTIMATED_DISTANCE: estimatedMet,
            _AVG_SPEED: estimatedMet / estimatedSec if estimatedSec and estimatedMet else None,
        }

    def _steps(self, steps_config) -> list:
        steps, step_order, child_step_id, repeatDuration = self._steps_recursive(steps_config, 0, None)
        return steps

    def _steps_recursive(self, steps_config, step_order, child_step_id) -> tuple[list[Any], Any, Any, Any | None]:
        repeatDuration = None
        steps_config_agg = [(1, steps_config[0])]

        for step_config in steps_config[1:]:
            (repeats, prev_step_config) = steps_config_agg[-1]
            if isinstance(step_config, list) and prev_step_config == step_config:  # repeated group
                steps_config_agg[-1] = (repeats + 1, step_config)  # type: ignore
            else:
                steps_config_agg.append((1, step_config))

        steps: list = []
        for repeats, step_config in steps_config_agg:
            step_order = step_order + 1
            if isinstance(step_config, list):
                child_step_id = child_step_id + 1 if child_step_id else 1

                repeat_step_order = step_order
                repeat_child_step_id = child_step_id

                repeatDuration = step_config[0][_REPEAT_DURATION] if _REPEAT_DURATION in step_config[0] else None,
                repeatDuration = repeatDuration[0]

                nested_steps, step_order, child_step_id, amrat = self._steps_recursive(
                    step_config, step_order, child_step_id)
                steps.append(self._repeat_step(repeat_step_order, repeat_child_step_id, repeats, nested_steps,
                                               repeatDuration))
            else:
                steps.append(self._interval_step(step_config, child_step_id, step_order))

        return steps, step_order, child_step_id, repeatDuration

    def create_workout(self, workout_id=None, workout_owner_id=None, workout_author=None) -> dict:
        return {
            _WORKOUT_ID: workout_id,
            _WORKOUT_OWNER_ID: workout_owner_id,
            _WORKOUT_NAME: self.get_workout_name(),
            _DESCRIPTION: self._generate_description(),
            _WORKOUT_SPORT_TYPE: get_sport_type(self.sport_type),
            _WORKOUT_SUBSPORT_TYPE: self.subsport,
            _AUTHOR: workout_author,
            **self.get_estimated_duration(),
            _WORKOUT_SEGMENTS: [
                {
                    _WORKOUT_ORDER: 1,
                    _WORKOUT_SPORT_TYPE: get_sport_type(self.sport_type),
                    _WORKOUT_STEPS: self._steps(self.config.get(_STEPS))
                }
            ],
            **get_pool('25m' if self.sport_type == 'swimming' else None),
            **get_estimate('DISTANCE_ESTIMATED' if self.sport_type == 'running' and self.mileage > 0 else None),
        }

    def _repeat_step(self, step_order, child_step_id, repeats, nested_steps, repeatDuration) -> dict:
        return {
            _TYPE: _REPEAT_GROUP,
            _STEP_ORDER: step_order,
            _STEP_TYPE: get_step_type('repeat'),
            _CHILD_STEP_ID: child_step_id,
            _ITERATIONS: repeats if not repeatDuration else None,
            _WORKOUT_STEPS: nested_steps,
            _REPEAT: False,
            _END_CONDITION: get_end_condition('time') if repeatDuration else None,
            _PREFERRED_END_CONDITION_UNIT: WorkoutStep.end_condition_unit('time') if repeatDuration else None,
            _END_CONDITION_VALUE: Duration(repeatDuration).to_seconds() if repeatDuration else None,
        }

    def _interval_step(self, step_config, child_step_id, step_order) -> dict:
        return WorkoutStep(
            order=step_order,
            child_step_id=child_step_id,
            description=step_config.get(_DESCRIPTION) if _DESCRIPTION in step_config else None,
            step_type=step_config[_TYPE] if _TYPE in step_config else None,
            end_condition=WorkoutStep._end_condition(step_config)[_CONDITION_TYPE_KEY],
            end_condition_value=step_config[_DURATION] if _DURATION in step_config else None,
            category=step_config[_CATEGORY] if _CATEGORY in step_config else None,
            exerciseName=step_config[_EXERCISE_NAME] if _EXERCISE_NAME in step_config else None,
            target=Target(
                target=self._target_type(step_config)[_WORKOUT_TARGET_KEY],
                value_one=self._target_value(step_config, 'min'),
                value_two=self._target_value(step_config, 'max'),
                zone=self._target_value(step_config, 'zone') if 'zone' in step_config else None,
                secondary=False
            ),
            secondary_target=Target(
                target=self._target_type(step_config, _SECONDARY in step_config)[_WORKOUT_TARGET_KEY],
                value_one=self._target_value(step_config, 'min', _SECONDARY in step_config),
                value_two=self._target_value(step_config, 'max', _SECONDARY in step_config),
                zone=self._target_value(
                    step_config, 'zone', _SECONDARY in step_config) if 'zone' in step_config else None,
                secondary=True
            ) if _SECONDARY in step_config else None,
            weight=step_config[_WEIGHT] if _WEIGHT in step_config else None
        ).create_workout_step()

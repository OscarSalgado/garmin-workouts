from datetime import date
from unittest.mock import MagicMock, patch
from garminworkouts.garmin.garminclient import GarminClient


def test_get_calendar(authed_gclient: GarminClient) -> None:
    year = str(date.today().year)
    month = str(date.today().month - 1)
    url: str = f"{GarminClient._CALENDAR_SERVICE_ENDPOINT}/year/{year}/month/{month}"

    assert authed_gclient.get(url)

    updateable_elements, note_elements = authed_gclient.get_calendar(date.today())
    assert len(updateable_elements) >= 0
    assert len(note_elements) >= 0


def test_get_calendar_workout(authed_gclient: GarminClient) -> None:
    with patch.object(authed_gclient, 'get') as mock_get, \
            patch.object(authed_gclient, 'delete') as mock_delete:
        mock_get.return_value.json.return_value = {
            "calendarItems": [
                {
                    "itemType": "workout",
                    "workoutId": "123",
                    "date": "2021-01-01",
                    "title": "Test Workout",
                },
            ],
        }
        mock_delete.return_value = MagicMock(status_code=200)

        updateable_elements, note_elements = authed_gclient.get_calendar(date.today())
        assert len(updateable_elements) >= 0
        assert len(note_elements) >= 0


def test_get_calendar_activity_makes_no_detail_request(authed_gclient: GarminClient) -> None:
    with patch.object(authed_gclient, 'get') as mock_get, \
            patch.object(authed_gclient, 'get_activity_workout') as mock_activity:
        mock_get.return_value.json.return_value = {
            "calendarItems": [
                {"itemType": "activity", "id": "123", "date": "2021-01-01", "title": "Test Activity"},
            ],
        }
        updateable_elements, note_elements = authed_gclient.get_calendar(date.today())
        assert updateable_elements == []
        assert note_elements == {}
        mock_activity.assert_not_called()


def _months_response(by_month: dict):
    def side_effect(url):
        month = int(url.rsplit('/', 1)[1])
        return MagicMock(json=lambda: {"calendarItems": by_month.get(month, [])})
    return side_effect


def test_get_calendar_spans_month_boundary(authed_gclient: GarminClient) -> None:
    by_month = {11: [{"itemType": "workout", "id": 1, "workoutId": "1", "date": "2026-12-02", "title": "Dec WO"}]}
    with patch.object(authed_gclient, 'get') as mock_get:
        mock_get.side_effect = _months_response(by_month)
        ue, _ = authed_gclient.get_calendar(date(2026, 11, 28), days=7)
    urls = [c.args[0] for c in mock_get.call_args_list]
    assert [u.split('/year/')[1] for u in urls] == ['2026/month/9', '2026/month/10', '2026/month/11']
    assert ue == ["Dec WO"]


def test_get_calendar_year_rollover_and_dedup(authed_gclient: GarminClient) -> None:
    item = {"itemType": "workout", "id": 7, "workoutId": "7", "date": "2027-01-02", "title": "Jan WO"}
    with patch.object(authed_gclient, 'get') as mock_get:
        mock_get.side_effect = _months_response({11: [item], 0: [item]})
        ue, _ = authed_gclient.get_calendar(date(2026, 12, 29), days=7)
    urls = [c.args[0].split('/year/')[1] for c in mock_get.call_args_list]
    assert urls == ['2026/month/10', '2026/month/11', '2027/month/0']
    assert ue == ["Jan WO"]


def test_get_calendar_first_day_deletes_previous_month(authed_gclient: GarminClient) -> None:
    by_month = {9: [{"itemType": "workout", "id": 1, "workoutId": "1", "date": "2026-10-30", "title": "Old"}]}
    with patch.object(authed_gclient, 'get') as mock_get, \
            patch.object(authed_gclient, 'delete_workout') as mock_delete:
        mock_get.side_effect = _months_response(by_month)
        ue, _ = authed_gclient.get_calendar(date(2026, 11, 1), days=7)
    mock_delete.assert_called_once_with("1")
    assert ue == []


def custom_get_side_effect_note(arg) -> MagicMock:
    date_w: date = date.today()
    year = str(date_w.year)
    month = str(date_w.month - 1)

    a = MagicMock(status_code=404)
    if arg == f"{GarminClient._CALENDAR_SERVICE_ENDPOINT}/year/{year}/month/{month}":
        a = MagicMock(json=lambda: {
            "calendarItems": [
                {
                    "itemType": "note",
                    "id": "123",
                    "date": "2021-01-01",
                    "trainingPlanId": "123",
                },
                {
                    "itemType": "note",
                    "id": "123",
                    "date": "2021-01-01",
                    "trainingPlanId": None,
                },
            ],
        })
    return a


def custom_delete_side_effect_note(arg) -> MagicMock:
    plan_id = '123'
    note_id = '123'

    a = MagicMock(status_code=404)
    if arg == f"{GarminClient._TRAINING_PLAN_SERVICE_ENDPOINT}/noteTask/{plan_id}/{note_id}":
        a = MagicMock(status_code=200, json=lambda: {
            "noteName": "Test Note",
        })
    elif arg == f"{GarminClient._CALENDAR_SERVICE_ENDPOINT}/note/{note_id}":
        a = MagicMock(status_code=200, json=lambda: {
            "noteName": "Test Note",
        })
    return a


def test_get_calendar_note(authed_gclient: GarminClient) -> None:
    with patch.object(authed_gclient, 'get') as mock_get, \
         patch.object(authed_gclient, 'delete') as mock_delete:
        mock_get.side_effect = custom_get_side_effect_note
        mock_delete.side_effect = custom_delete_side_effect_note

        updateable_elements, note_elements = authed_gclient.get_calendar(date.today())
        assert len(updateable_elements) >= 0
        assert len(note_elements) >= 0

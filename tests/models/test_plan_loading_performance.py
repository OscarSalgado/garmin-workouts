import argparse
import glob
import os
import subprocess
import sys
from datetime import date, timedelta

import yaml

from garminworkouts.config.includeloader import IncludeLoader
from garminworkouts.models.settings import planning_workout_files, settings

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLAN = 'trainingplans/Running/Napier/Half/Advanced/*/*.yaml'


def test_window_matches_full_load_in_window():
    race_info = {'year': 2026, 'month': 12, 'day': 20}
    planning = {'p': {'workouts': [PLAN], **race_info}}
    race = date(2026, 12, 20)
    # Window centred on a day that contains plan files
    window = (race - timedelta(weeks=6), race - timedelta(weeks=4))
    args = argparse.Namespace(trainingplan='p')

    full_w, full_n, _, _ = settings(args, planning)
    win_w, win_n, _, _ = settings(args, planning, window=window)

    in_window = {w.get_workout_name() for w in full_w if window[0] <= w.get_workout_date()[0] <= window[1]}
    assert in_window
    assert {w.get_workout_name() for w in win_w} == in_window
    assert len(win_w) < len(full_w)
    in_window_notes = {n.get_name() for n in full_n if window[0] <= n.get_date()[0] <= window[1]}
    assert {n.get_name() for n in win_n} == in_window_notes


def test_window_keeps_non_conventional_files():
    args = argparse.Namespace(trainingplan='events/*/*/*.yaml')
    full, _, _ = planning_workout_files(args)
    windowed, _, _ = planning_workout_files(argparse.Namespace(trainingplan='events/*/*/*.yaml'),
                                            window=(date(2000, 1, 1), date(2000, 1, 2)))
    assert sorted(windowed) == sorted(full)


def test_window_filters_conventional_files():
    args = argparse.Namespace(trainingplan=PLAN)
    full, _, _ = planning_workout_files(args)
    windowed, _, _ = planning_workout_files(argparse.Namespace(trainingplan=PLAN),
                                            window=(date.today() - timedelta(days=1),
                                                    date.today() + timedelta(days=14)))
    assert len(full) == len(glob.glob(PLAN)) > len(windowed)


def test_settings_import_does_not_load_garminconnect():
    code = 'import sys, garminworkouts.models.settings; ' \
           'sys.exit(1 if "garminconnect" in sys.modules else 0)'
    assert subprocess.run([sys.executable, '-c', code], cwd=ROOT).returncode == 0


def test_include_loader_uses_libyaml_when_available():
    if yaml.__with_libyaml__:
        assert issubclass(IncludeLoader, yaml.CSafeLoader)
    else:
        assert issubclass(IncludeLoader, yaml.SafeLoader)


def test_memoised_load_matches_uncached_load():
    from unittest.mock import patch

    import garminworkouts.models.pace as pace_module
    import garminworkouts.models.time as time_module
    import garminworkouts.models.workout as workout_module

    planning = {'p': {'workouts': [PLAN], 'year': 2026, 'month': 12, 'day': 20}}

    def load():
        workouts, _, _, _ = settings(argparse.Namespace(trainingplan='p'), planning)
        return [w.create_workout() for w in workouts]

    # Originals must be captured before patching: the module attributes are replaced inside the ``with``.
    raw_parse = time_module.parse_seconds.__wrapped__
    raw_zones = workout_module._hr_zone_values.__wrapped__

    time_module.parse_seconds.cache_clear()
    workout_module._hr_zone_values.cache_clear()
    cached = load()
    with patch.object(time_module, 'parse_seconds', raw_parse), \
            patch.object(pace_module, 'parse_seconds', raw_parse), \
            patch.object(workout_module, '_hr_zone_values', raw_zones):
        uncached = load()

    assert cached and len(cached) == len(uncached)
    assert time_module.parse_seconds.cache_info().hits > 0
    assert cached == uncached

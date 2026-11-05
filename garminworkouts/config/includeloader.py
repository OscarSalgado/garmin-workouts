# Import strength generators lazily inside `generator_struct` to avoid
# loading potentially large/generated modules at import time. Tests and
# non-strength flows don't need these submodules during module import.
import datetime
import logging
import os
import re

import yaml

from garminworkouts.config.generators import cycling, running, swimming

logger = logging.getLogger(__name__)


@staticmethod
def extract_duration(s) -> str:
    if 'min' in s:
        return str(datetime.timedelta(minutes=float(s.split('min')[0])))
    elif 'reps' in s:
        return s.split('reps')[0]
    elif 's' in s:
        return str(datetime.timedelta(seconds=float(s.split('s')[0])))
    elif ':' in s or 'km' in s:
        return s
    elif 'mile' in s:
        return str(float(s.split('mile')[0])*1.609) + 'km'
    elif 'm' in s:
        return s
    elif 'k' in s:
        return s.split('k')[0] + 'km'
    elif 'half' in s:
        return '21.1km'
    else:
        return s.replace(',', '.') + 'km'


@staticmethod
def step_generator(s, duration, objective) -> dict | list[dict]:
    step = re.split(r'[><]', s)[-1]
    step = step.lstrip('p')
    return generator_struct(s, duration, objective, step)


@staticmethod
def generator_struct(name, duration, objective, step) -> dict | list[dict]:
    # Lazy import to avoid ImportError when strength generators are incomplete
    try:
        from garminworkouts.config.generators import strength  # type: ignore
    except Exception:
        strength = None

    step_generators = {
        'R0': running.simple_step.R0_step_generator,
        'R1': running.simple_step.R1_step_generator,
        'R1p': running.simple_step.R1p_step_generator,
        'R2': lambda d: running.simple_step.R2_step_generator(d, name),
        'R3': lambda d: running.simple_step.R3_step_generator(d, name),
        'R3p': running.simple_step.R3p_step_generator,
        'R4': running.simple_step.R4_step_generator,
        'R5': running.simple_step.R5_step_generator,
        'R6': running.simple_step.R6_step_generator,
        'H0': running.simple_step.H0_step_generator,
        'H0c': cycling.simple_step.H0c_step_generator,
        'H1': running.simple_step.H1_step_generator,
        'H1p': running.simple_step.H1p_step_generator,
        'H2': running.simple_step.H2_step_generator,
        'H3': running.simple_step.H3_step_generator,
        'H3p': running.simple_step.H3p_step_generator,
        'P0': cycling.simple_step.P0_step_generator,
        'P1': cycling.simple_step.P1_step_generator,
        'P1p': cycling.simple_step.P1p_step_generator,
        'P2': cycling.simple_step.P2_step_generator,
        'P3': cycling.simple_step.P3_step_generator,
        'P3p': cycling.simple_step.P3p_step_generator,
        'P4': cycling.simple_step.P4_step_generator,
        'P5': cycling.simple_step.P5_step_generator,
        'P6': cycling.simple_step.P6_step_generator,
        'P7': cycling.simple_step.P7_step_generator,
        'S0': swimming.simple_step.S0_step_generator,
        'S1': swimming.simple_step.S1_step_generator,
        'S1p': swimming.simple_step.S1p_step_generator,
        'S2': swimming.simple_step.S2_step_generator,
        'S3': swimming.simple_step.S3_step_generator,
        'S3p': swimming.simple_step.S3p_step_generator,
        'S4': swimming.simple_step.S4_step_generator,
        'S5': swimming.simple_step.S5_step_generator,
        'S6': swimming.simple_step.S6_step_generator,
        'S7': swimming.simple_step.S7_step_generator,
        'Hcyclingoutdoor': cycling.simple_step.Hcyclingoutdoor_step_generator,
        'Hwalking': running.simple_step.Hwalking_step_generator,
        'intervals': lambda d: running.multi_step.Rseries_generator(d, objective),
        'Pintervals': lambda d: cycling.multi_step.Pseries_generator(d, objective),
        'Sintervals': lambda d: running.multi_step.Rseries_generator(d, objective),
        'recovery': lambda d: running.simple_step.recovery_step_generator(d, 'p' in name),
        'aerobic': lambda d: running.simple_step.aerobic_step_generator(d, 'p' in name),
        'lt': lambda d: running.simple_step.lt_step_generator(d, name, 'p' in name),
        'lr': lambda d: running.simple_step.lr_step_generator(d, 'p' in name),
        'marathon': lambda d: running.simple_step.marathon_step_generator(d, name),
        'hm': lambda d: running.simple_step.hm_step_generator(d, name),
        'tuneup': running.simple_step.tuneup_step_generator,
        'warmup': running.simple_step.warmup_step_generator,
        'cooldown': lambda d: running.simple_step.cooldown_step_generator(d, 'p' in name),
        'walk': running.simple_step.walk_step_generator,
        'stride': running.multi_step.stride_generator,
        'longhill': running.multi_step.longhill_generator,
        'hill': running.multi_step.hill_generator,
        'acceleration': running.multi_step.acceleration_generator,
        'series': running.multi_step.series_generator,
        'anaerobic': running.multi_step.anaerobic_generator,
        'race': lambda d: running.multi_step.race_generator(d, objective),
        'PlankPushHold': strength.multi_step.plank_push_hold_generator,
        'PlankPushAngel': strength.multi_step.plank_push_angel_generator,
        'CalfHoldLunge': strength.multi_step.calf_hold_lunge_generator,
        'CalfLungeSide': strength.multi_step.calf_lunge_side_generator,
        'CalfLungeSquat': strength.multi_step.calf_lunge_squat_generator,
        'CalfSquatHold': strength.multi_step.calf_squat_hold_generator,
        'ClimberShouldertapPlankrot': strength.multi_step.climber_shoulder_tap_plank_rot_generator,
        'CalfHoldSquat': strength.multi_step.calf_hold_squat_generator,
        'LegRaiseHoldSitup': strength.multi_step.leg_raise_hold_situp_generator,
        'LegRaiseHoldSKneetwist': strength.multi_step.leg_raise_hold_kneetwist_generator,
        'MaxPushups': strength.multi_step.max_pushups_generator,
        'ShoulderTapUpdownPlankHold': strength.multi_step.shoulder_tap_updown_plank_hold_generator,
        'FlutterKickCrunch': strength.multi_step.flutter_kick_circle_high_crunch_generator,
        'PlankRotationWalkOutAltRaises': strength.multi_step.plank_rotation_walkout_altraises_generator,
    }

    generator = step_generators.get(step)
    if generator:
        return generator(duration)
    else:
        if strength:
            try:
                func_name = camel_to_snake(step) + '_generator'
                if hasattr(strength.multi_step, func_name):
                    return getattr(strength.multi_step, func_name)(duration)
                else:
                    logger.warning(f"Unknown strength exercise: {step} (function {func_name} not found)")
                    return {}
            except AttributeError as e:
                logger.warning(f"AttributeError for strength exercise {step}: {e}")
                return {}
            except Exception as e:
                logger.warning(f"Unexpected error for strength exercise {step}: {e}")
                return {}
        return {}


def camel_to_snake(name):
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)).lower()


# libyaml's C loader is considerably faster; fall back to the pure-Python one when PyYAML lacks it.
_BaseLoader = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)


class IncludeLoader(_BaseLoader):  # type: ignore[misc, valid-type]

    def __init__(self, stream) -> None:
        self._root = os.path.split(stream.name)[0]  # type: ignore

        super().__init__(stream)

    def include(self, node: yaml.Node):
        filename: str = os.path.join(self._root, self.construct_scalar(node))  # type: ignore

        if filename and os.path.isfile(filename):
            with open(filename, 'r') as f:
                d = yaml.load(f, IncludeLoader)
        else:
            d = self.generate_step_from_filename(filename)

        if isinstance(d, list) and len(d) == 1:
            d = d[0]

        return d

    @staticmethod
    def generate_step_from_filename(filename):
        try:
            s = os.path.split(filename)[-1].split('.')[0].split('_')
            name = s[0]
            duration = extract_duration(s[1]) if len(s) >= 2 else ''

            if 'intervals' in name:
                duration = [extract_duration(s[1]), extract_duration(s[2])]
                s = name.split('-')
                name = s[0]
                objective = [s[1], s[2]]
            else:
                objective = int(s[2].split('sub')[1]) if len(s) >= 3 else 0

            return step_generator(name, duration, objective)
        except (ValueError, IndexError):
            return []


IncludeLoader.add_constructor('!include', IncludeLoader.include)

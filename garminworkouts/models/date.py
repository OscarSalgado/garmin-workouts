from datetime import date, timedelta


def get_date(name, race, date_ini) -> tuple[date, int, int]:
    try:
        parts = name.replace('-', '_').lstrip('RDW').split('_')
        week = int(parts[0].lstrip('D')) if len(parts) > 1 else 0
        week = -week if ('R' in name or 'D' in name) else week
        day = int(parts[1].lstrip('D').replace('a', '').replace('b', '')
                  ) if len(parts) > 1 else int(parts[0].lstrip('D'))
        day = day if day < 8 else day if len(parts) == 1 else 0
        return race - timedelta(weeks=week + 1) + timedelta(days=day), week, day
    except ValueError:
        if isinstance(date_ini, dict):
            return date(
                year=date_ini.get('year', 2024),
                month=date_ini.get('month', 1),
                day=date_ini.get('day', 1)), 0, 0
        else:
            return date.today(), 0, 0


def get_stem_date(stem: str, race: date) -> date | None:
    """Date a plan file with a conventional stem (``R3_2``, ``21_1``...) falls on, or ``None`` if the stem does not
    follow the convention (such files cannot be placed without parsing them)."""
    try:
        parts = stem.replace('-', '_').lstrip('RDW').split('_')
        if len(parts) > 2 or not all(p.lstrip('D').replace('a', '').replace('b', '').isdigit() for p in parts):
            return None
        return get_date(stem, race, None)[0]
    except (ValueError, IndexError):
        return None

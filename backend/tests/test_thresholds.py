"""Ölçüm eşikleri (uyarı üretimi) ve hedef aralıklar."""

import pytest

from app.models import MeasurementType as T
from app.models import Severity as S
from app.services.thresholds import evaluate_measurement, is_in_target


@pytest.mark.parametrize("mtype,value,value2,expected", [
    (T.glucose_fasting, 110, None, None),
    (T.glucose_fasting, 53, None, S.critical),
    (T.glucose_fasting, 54, None, S.warning),
    (T.glucose_fasting, 69, None, S.warning),
    (T.glucose_fasting, 70, None, None),
    (T.glucose_fasting, 181, None, S.warning),
    (T.glucose_postprandial, 181, None, None),  # tokluk için 180 üstü uyarı değil
    (T.glucose_postprandial, 301, None, S.critical),
    (T.blood_pressure, 120, 80, None),
    (T.blood_pressure, 180, 90, S.critical),
    (T.blood_pressure, 150, 120, S.critical),
    (T.blood_pressure, 160, 90, S.warning),
    (T.blood_pressure, 140, 100, S.warning),
    (T.blood_pressure, 85, 60, S.warning),
    (T.blood_pressure, 110, 55, S.warning),
])
def test_evaluate_measurement(mtype, value, value2, expected):
    hit = evaluate_measurement(mtype, value, value2)
    assert (hit.severity if hit else None) == expected
    if hit:
        assert ("mg/dL" if mtype != T.blood_pressure else "mmHg") in hit.message


def test_is_in_target():
    assert is_in_target(T.glucose_fasting, 80) and is_in_target(T.glucose_fasting, 130)
    assert not is_in_target(T.glucose_fasting, 131)
    assert is_in_target(T.glucose_postprandial, 179) and not is_in_target(T.glucose_postprandial, 180)
    assert is_in_target(T.blood_pressure, 129, 79) and not is_in_target(T.blood_pressure, 129, 80)
    assert not is_in_target(T.blood_pressure, 120, None)

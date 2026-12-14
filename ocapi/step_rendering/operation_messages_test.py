#
# Copyright (c) 2026 Direction générale de la prévention des risques (DGPR).
#
# This file is part of OCAPI.
# See https://github.com/mte-dgpr/ocapi for further info.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
import pytest

from ocapi.step_rendering.operation_messages import build_target_operation_message
from ocapi.types import ErrorCode, Operation, OperationType, SubTarget, SubTargetType
from ocapi.utils.testing import make_testing_op


def _op(op_type: OperationType, sub_target: SubTarget | None = None) -> Operation:
    return make_testing_op(
        op_type,
        sub_target,
        operation_id="op-1",
        source_arrete="2019-08-09",
        source_article="12",
    )


@pytest.mark.parametrize("error_codes", [None, frozenset()])
def test_build_target_operation_message_success_status(
    error_codes: frozenset[ErrorCode] | None,
) -> None:
    msg = build_target_operation_message(_op(OperationType.REPLACE), error_codes)
    assert msg.operation_id == "op-1"
    assert msg.status == "success"


def test_build_target_operation_message_replace_success() -> None:
    msg = build_target_operation_message(_op(OperationType.REPLACE), frozenset())
    assert msg.text.startswith(
        "Les dispositions de cet article ont été automatiquement remplacées par celles "
        "prévues à l'article 12 de l'arrêté 2019-08-09."
    )


def test_build_target_operation_message_add_success() -> None:
    msg = build_target_operation_message(_op(OperationType.ADD), frozenset())
    assert msg.text.startswith(
        "Cet article a été automatiquement ajouté à partir de l'article 12 "
        "de l'arrêté 2019-08-09."
    )


@pytest.mark.parametrize(
    "sub_target",
    [
        None,
        SubTarget(type=SubTargetType.FULL_SECTION, description="all"),
        SubTarget(type=SubTargetType.PHRASE, position=1),
        SubTarget(type=SubTargetType.ALINEA, description="premier alinéa"),
    ],
)
def test_build_target_operation_message_removal_success(sub_target: SubTarget | None) -> None:
    """Whole-article and partial removals share the same wording."""
    msg = build_target_operation_message(_op(OperationType.REMOVE, sub_target), frozenset())
    assert msg.text == (
        "Cet article comporte des prescriptions qui ont été automatiquement supprimées "
        "selon l'article 12 de l'arrêté 2019-08-09. Vérifiez l'exactitude des "
        "dispositions supprimées avant d'effacer l'article modificatif."
    )


def test_build_target_operation_message_replace_failure() -> None:
    msg = build_target_operation_message(
        _op(OperationType.REPLACE), frozenset({ErrorCode.ERROR_FINDING_SUBTARGET})
    )
    assert msg.status == "failure"
    assert msg.text.startswith(
        "La prise en compte de la modification prévue par les dispositions de "
        "l'article 12 de l'arrêté 2019-08-09 n'a pas été jusqu'au bout de l'opération."
    )


@pytest.mark.parametrize(
    ("op_type", "expected"),
    [
        (
            OperationType.ADD,
            "L'ajout prévu par les dispositions de l'article 12 de l'arrêté 2019-08-09 "
            "n'a pas été jusqu'au bout de l'opération. Après vérification, vous pouvez "
            "intégrer manuellement les dispositions de l'article 12 de l'arrêté "
            "2019-08-09 ci-après.",
        ),
        (
            OperationType.REMOVE,
            "La suppression prévue par les dispositions de l'article 12 de l'arrêté "
            "2019-08-09 n'a pas été jusqu'au bout de l'opération. Après vérification, "
            "vous pouvez supprimer manuellement les dispositions concernées de cet article.",
        ),
    ],
)
def test_build_target_operation_message_add_remove_failure(
    op_type: OperationType, expected: str
) -> None:
    msg = build_target_operation_message(
        _op(op_type), frozenset({ErrorCode.ERROR_FINDING_SUBTARGET})
    )
    assert msg.status == "failure"
    assert "raison" not in msg.text
    assert expected == msg.text

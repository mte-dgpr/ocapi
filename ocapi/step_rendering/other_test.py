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
import logging

import pytest
from bs4 import BeautifulSoup, Tag

from ocapi.step_rendering.operation_messages import build_source_operation_messages
from ocapi.step_rendering.other import has_no_ops, make_permit_other
from ocapi.types import (
    ArticleHistory,
    ErrorCode,
    NodeId,
    Operation,
    OperationMessage,
    OperationType,
    SubTarget,
    SubTargetType,
)
from ocapi.utils.testing import make_testing_arrete

_EMPTY_AP = '<html><body data-arretify_version="0.2.0"><main data-spec="main"></main></body></html>'


def test_make_permit_other_splits_complements_and_modifying() -> None:
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    complement_no_ops = make_testing_arrete(
        "2021-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID COMPLEMENT A</div>
 <div data-spec="arrete_title">TITLE COMPLEMENT A</div>
 <main data-spec="main"><p>MAIN A</p></main>
</body></html>
""",
    )
    complement_with_ops = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID COMPLEMENT B</div>
 <div data-spec="arrete_title">TITLE COMPLEMENT B</div>
 <main data-spec="main"><p>MAIN B</p></main>
</body></html>
""",
    )
    operations = [
        Operation(
            id="op-1",
            source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
            target_id=NodeId(arrete_id="2020-01-01", article_id="1"),
            operation_type=OperationType.REPLACE,
            error_codes=frozenset(),
        )
    ]

    html = make_permit_other([principal_arrete, complement_no_ops, complement_with_ops], operations)

    assert 'data-spec="permit_complements"' in html
    assert 'data-spec="permit_complement"' in html
    assert "ID COMPLEMENT A" in html
    assert "TITLE COMPLEMENT A" in html
    assert "MAIN A" in html
    assert 'data-spec="permit_modifying"' in html
    assert "ID COMPLEMENT B" in html
    assert "TITLE COMPLEMENT B" in html
    assert "MAIN B" in html


def test_make_permit_other_includes_modifying_with_resolved_ops_only() -> None:
    """Active non-principal arrêtés with outgoing ops are modifying, even if all resolved."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID MOD RESOLVED</div>
 <div data-spec="arrete_title">TITLE MOD RESOLVED</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><h3>Art 1</h3><p>Source article</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-ok",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="3"),
        operation_type=OperationType.REPLACE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="3"): [
            {"version": 0, "title": "", "content": "old", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "new",
                "operation_id": "op-ok",
                "error_codes": frozenset(),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert 'data-spec="permit_modifying"' in html
    assert "ID MOD RESOLVED" in html
    assert "TITLE MOD RESOLVED" in html
    assert (
        "Les dispositions de cet article ont été automatiquement intégrées au permis "
        "consolidé en "
        "remplacement de celles prévues à l'article 3 de l'arrêté 2020-01-01."
    ) in html


def test_make_permit_other_includes_modifying_arretes_with_operation_messages() -> None:
    """Modifying arrêtés appear with operation result messages in source articles."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID MOD</div>
 <div data-spec="arrete_title">TITLE MOD</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><h3>Art 1</h3><p>Source article</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-1",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="3"),
        operation_type=OperationType.REPLACE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="3"): [
            {"version": 0, "title": "", "content": "old", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "old",
                "operation_id": "op-1",
                "error_codes": frozenset({ErrorCode.ERROR_FINDING_SUBTARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert 'data-spec="permit_modifying"' in html
    assert "ID MOD" in html
    assert "TITLE MOD" in html
    assert (
        "La prise en compte de la modification prévue dans ce présent article pour l'article "
        "3 de l'arrêté 2020-01-01 n'a pas été jusqu'au bout de l'opération."
    ) in html
    # Message should appear after the title, not at the end
    soup = BeautifulSoup(html, "html.parser")
    section = soup.find("section", attrs={"data-spec": "section_version"})
    assert isinstance(section, Tag)
    children = [c for c in section.children if isinstance(c, Tag) and c.name]
    assert children[0].name == "h3"
    assert children[1].get("data-spec") == "operation_result"


def test_make_permit_other_shows_unresolved_message_for_failed_operation() -> None:
    """Unresolved operations get a reason in source article messages."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID MOD</div>
 <div data-spec="arrete_title">TITLE MOD</div>
 <main data-spec="main">
  <section data-spec="section" data-number="2"><p>Source</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-err",
        source_id=NodeId(arrete_id="2022-01-01", article_id="2"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="5"),
        operation_type=OperationType.REMOVE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="5"): [
            {"version": 0, "title": "", "content": "old", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "old",
                "operation_id": "op-err",
                "error_codes": frozenset({ErrorCode.ERROR_FINDING_SUBTARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert "Opération de consolidation non résolue" in html
    assert "Opération de consolidation non résolue (abrogation)" in html
    assert "l'article 5 de l'arrêté 2020-01-01" in html
    assert "sous-cible" in html


def test_make_permit_other_skips_abrogated_modifying_arrete() -> None:
    """Abrogated modifying arrêtés are not displayed."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    abrogated = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <main data-spec="main">
  <section data-spec="section" data-number="1"><p>Gone</p></section>
 </main>
</body></html>
""",
        status=False,
    )
    op = Operation(
        id="op-1",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="1"),
        operation_type=OperationType.REPLACE,
    )

    html = make_permit_other([principal_arrete, abrogated], [op], history={})

    assert html == ""


@pytest.mark.parametrize(
    ("operation_type", "error_codes", "sub_target", "expected"),
    [
        (
            OperationType.REPLACE,
            frozenset(),
            None,
            "Les dispositions de cet article ont été automatiquement intégrées au permis "
            "consolidé en remplacement de celles prévues à l'article 8.1.1 de l'arrêté "
            "2012-02-21. "
            "Vérifiez l'exactitude des dispositions modifiées avant d'effacer cet article.",
        ),
        (
            OperationType.REPLACE,
            frozenset({ErrorCode.ERROR_EXTRACTING_OPERAND}),
            None,
            "La prise en compte de la modification prévue dans ce présent article pour "
            "l'article 8.1.1 de l'arrêté 2012-02-21 n'a pas été jusqu'au bout de l'opération. "
            "Après vérification, vous pouvez intégrer manuellement les dispositions de cet "
            "article "
            "vers l'article 2 de l'arrêté 2022-01-01 et effacer le présent article.",
        ),
        (
            OperationType.ADD,
            frozenset(),
            None,
            "L'article suivant a été automatiquement ajouté dans l'article 8.1.1 de l'arrêté "
            "2012-02-21. Vérifiez l'exactitude des dispositions ajoutées avant d'effacer "
            "l'article modificatif.",
        ),
        (
            OperationType.ADD,
            frozenset({ErrorCode.ERROR_EXTRACTING_OPERAND}),
            None,
            "L'ajout de cet article dans l'article 8.1.1 de l'arrêté 2012-02-21 n'a pas "
            "fonctionné. Vous pouvez vérifier si l'arrêté 2012-02-21 est intégré dans la "
            "sélection des arrêtés intégrés au permis consolidé. Si l'arrêté était présent, "
            "vous pouvez intégrer manuellement les dispositions de cet article dans l'arrêté "
            "2012-02-21 et l'effacer après vérification. Si l'arrêté était manquant, vous "
            "pouvez (si nécessaire) regénérer un nouveau permis avec tous les arrêtés "
            "nécessaires (<!> risque de perte d'information sur le permis actuel).",
        ),
        (
            OperationType.REMOVE,
            frozenset(),
            SubTarget(type=SubTargetType.FULL_SECTION, description="ALL"),
            "La suppression prévue dans l'article 8.1.1 de l'arrêté 2012-02-21 a été réalisée "
            "automatiquement. Vérifiez l'exactitude des dispositions supprimées avant "
            "d'effacer cet article.",
        ),
        (
            OperationType.REMOVE,
            frozenset({ErrorCode.ERROR_EXTRACTING_OPERAND}),
            None,
            "Opération de consolidation non résolue (abrogation) dans l'article 8.1.1 de "
            "l'arrêté 2012-02-21 (raison\u00a0: Le contenu de l'opération n'a pas pu être extrait "
            "de l'arrêté modificatif)",
        ),
        (
            OperationType.REMOVE,
            frozenset({ErrorCode.MISSING_ARRETE}),
            None,
            "La suppression prévue par cet article dans l'article 8.1.1 de l'arrêté "
            "2012-02-21 n'a pas fonctionné. Vous pouvez vérifier si l'arrêté 2012-02-21 est "
            "intégré dans la sélection des arrêtés intégrés au permis consolidé. Si l'arrêté "
            "était présent, vous pouvez supprimer manuellement les dispositions de cet article "
            "dans l'arrêté 2012-02-21 et l'effacer après vérification. Si l'arrêté était "
            "manquant, vous pouvez (si nécessaire) regénérer un nouveau permis avec tous les "
            "arrêtés nécessaires (<!> risque de perte d'information sur le permis actuel).",
        ),
        (
            OperationType.REMOVE,
            frozenset(),
            SubTarget(type=SubTargetType.ALINEA, description="premier alinéa"),
            "La suppression prévue dans l'article 8.1.1 de l'arrêté 2012-02-21 a été réalisée "
            "automatiquement. Vérifiez l'exactitude des dispositions supprimées avant "
            "d'effacer cet article.",
        ),
    ],
)
def test_build_source_operation_messages_uses_only_specified_wording(
    operation_type: OperationType,
    error_codes: frozenset[ErrorCode],
    sub_target: SubTarget | None,
    expected: str,
) -> None:
    operation = Operation(
        id="op-1",
        source_id=NodeId(arrete_id="2022-01-01", article_id="2"),
        target_id=NodeId(arrete_id="2012-02-21", article_id="8.1.1"),
        operation_type=operation_type,
        error_codes=error_codes,
        sub_target=sub_target,
    )

    assert build_source_operation_messages(
        "2022-01-01", [operation], {}, modifying_arrete=True
    ) == {"2": [OperationMessage("op-1", "failure" if error_codes else "success", expected)]}


def test_operation_result_status_uses_resolved_version_over_detection_errors() -> None:
    op = Operation(
        id="op-resolved",
        source_id=NodeId(arrete_id="2022-01-01", article_id="2"),
        target_id=NodeId(arrete_id="2012-02-21", article_id="8.1.1"),
        operation_type=OperationType.REPLACE,
        error_codes=frozenset({ErrorCode.ERROR_EXTRACTING_OPERAND}),
    )
    history: ArticleHistory = {
        op.target_id: [
            {
                "version": 1,
                "title": "",
                "content": "resolved",
                "operation_id": op.id,
                "error_codes": frozenset(),
            }
        ]
    }
    messages = build_source_operation_messages("2022-01-01", [op], history)
    assert messages["2"][0].operation_id == "op-resolved"
    assert messages["2"][0].status == "success"


def test_target_all_shows_arrete_only() -> None:
    """Target article_id=ALL displays only the arrêté reference, no article number."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID</div>
 <div data-spec="arrete_title">TITLE</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><p>Source</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-all",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="ALL"),
        operation_type=OperationType.REPLACE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="ALL"): [
            {"version": 0, "title": "", "content": "", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "x",
                "operation_id": "op-all",
                "error_codes": frozenset({ErrorCode.ERROR_EXTRACTING_TARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert "l'arrêté 2020-01-01" in html
    assert "l'article ALL" not in html


def test_make_permit_other_includes_appendix_with_operation_messages() -> None:
    """Operations sourced from an appendix article get a message inside the appendix."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID</div>
 <div data-spec="arrete_title">TITLE</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><h3>Art 1</h3><p>Main</p></section>
 </main>
 <footer data-spec="appendix">
  <section data-spec="section" data-number="2.1"><h4>Annexe 2.1</h4><p>Body</p></section>
 </footer>
</body></html>
""",
    )
    op = Operation(
        id="op-app",
        source_id=NodeId(arrete_id="2022-01-01", article_id="APPENDIX:2.1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="3"),
        operation_type=OperationType.REPLACE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="3"): [
            {"version": 0, "title": "", "content": "old", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "old",
                "operation_id": "op-app",
                "error_codes": frozenset({ErrorCode.ERROR_FINDING_SUBTARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert 'data-spec="permit_modifying"' in html
    assert 'data-spec="appendix"' in html
    assert "Annexe 2.1" in html
    soup = BeautifulSoup(html, "html.parser")
    appendix_section = soup.find("section", attrs={"data-number": "2.1"})
    assert isinstance(appendix_section, Tag)
    msg = appendix_section.find("div", attrs={"data-spec": "operation_result"})
    assert isinstance(msg, Tag)
    assert (
        "La prise en compte de la modification prévue dans ce présent article pour l'article "
        "3 de l'arrêté 2020-01-01 n'a pas été jusqu'au bout de l'opération."
    ) in msg.get_text()
    assert "l'article 3 de l'arrêté 2020-01-01" in msg.get_text()


def test_target_new_article_strips_prefix() -> None:
    """Target article_id=NEW_ARTICLE:4.1 renders as 'l'article 4.1'."""
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID</div>
 <div data-spec="arrete_title">TITLE</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><p>Source</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-new",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="NEW_ARTICLE:4.1"),
        operation_type=OperationType.ADD,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="NEW_ARTICLE:4.1"): [
            {
                "version": 0,
                "title": "",
                "content": "new",
                "operation_id": "op-new",
                "error_codes": frozenset({ErrorCode.ERROR_FINDING_SUBTARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert "l'article 4.1" in html
    assert "NEW_ARTICLE" not in html


# ---------------------------------------------------------------------------
# has_no_ops
# ---------------------------------------------------------------------------


def test_has_no_ops_returns_true_without_operation() -> None:
    arrete_file = make_testing_arrete(
        "2021-01-01", '<html><body data-arretify_version="0.2.0"></body></html>'
    )
    assert has_no_ops(arrete_file, []) is True


def test_has_no_ops_returns_true_when_operations_target_this_arrete() -> None:
    arrete_file = make_testing_arrete(
        "2021-01-01", '<html><body data-arretify_version="0.2.0"></body></html>'
    )
    operations = [
        Operation(
            id="op-1",
            source_id=NodeId(arrete_id="2020-01-01", article_id="1"),
            target_id=NodeId(arrete_id="2021-01-01", article_id="1"),
            operation_type=OperationType.REPLACE,
        )
    ]
    assert has_no_ops(arrete_file, operations) is True


def test_has_no_ops_returns_false_with_outgoing_ops() -> None:
    arrete = make_testing_arrete("2021-01-01", _EMPTY_AP)
    ops = [
        Operation(
            id="op-1",
            source_id=NodeId(arrete_id="2021-01-01", article_id="2"),
            target_id=NodeId(arrete_id="2020-01-01", article_id="2"),
            operation_type=OperationType.ADD,
        ),
    ]
    assert has_no_ops(arrete, ops) is False


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------


def test_injects_message_only_in_first_duplicate_section(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When a modifying arrêté has duplicate data-number sections, messages appear only once."""
    caplog.set_level(logging.WARNING, logger="ocapi.step_rendering.operation_messages")
    principal_arrete = make_testing_arrete("2020-01-01", _EMPTY_AP)
    modifying = make_testing_arrete(
        "2022-01-01",
        """
<html><body data-arretify_version="0.2.0">
 <div data-spec="identification">ID MOD</div>
 <div data-spec="arrete_title">TITLE MOD</div>
 <main data-spec="main">
  <section data-spec="section" data-number="1"><h3>Art 1</h3><p>First</p></section>
  <section data-spec="section" data-number="1"><h3>Art 1</h3><p>Second</p></section>
 </main>
</body></html>
""",
    )
    op = Operation(
        id="op-1",
        source_id=NodeId(arrete_id="2022-01-01", article_id="1"),
        target_id=NodeId(arrete_id="2020-01-01", article_id="3"),
        operation_type=OperationType.REPLACE,
    )
    history: ArticleHistory = {
        NodeId(arrete_id="2020-01-01", article_id="3"): [
            {"version": 0, "title": "", "content": "old", "operation_id": None},
            {
                "version": 1,
                "title": "",
                "content": "old",
                "operation_id": "op-1",
                "error_codes": frozenset({ErrorCode.ERROR_FINDING_SUBTARGET}),
            },
        ],
    }

    html = make_permit_other([principal_arrete, modifying], [op], history=history)

    assert html.count("La prise en compte de la modification prévue") == 1
    assert any(
        "Duplicate article_id encountered in arrete while injecting operation messages"
        in rec.message
        and "article_id=1" in rec.message
        for rec in caplog.records
    )

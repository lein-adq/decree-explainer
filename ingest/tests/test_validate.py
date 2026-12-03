from observatorio.analysis.schema import Cita, Claim, Ficha, Purpose, Scenario
from observatorio.analysis.validate import load_blocklist, normalize, validate_ficha
from observatorio.models import Article

ARTS = [
    Article(key="art-1", kind="articulo", number="1", heading="OBJETO", chapter=None, ordinal=0,
            text="El presente Decreto Supremo tiene por objeto\nestabilizar el precio del «pan de batalla»."),
    Article(key="art-2", kind="articulo", number="2", heading=None, chapter=None, ordinal=1,
            text="Se autoriza al Ministerio de Desarrollo Productivo transferir recursos."),
]


def claim(text="Fija el objeto del decreto.", key="art-1", fragment="tiene por objeto"):
    return Claim(text=text, citations=[Cita(article_key=key, fragment=fragment)])


def ficha(**over) -> Ficha:
    base = dict(
        what_it_says=[claim()],
        purpose_and_mechanisms=Purpose(purpose=claim(), character=None, scope=None, executor=None, term=None,
                                       legal_framework=[]),
        affected=[], in_force=None, needs_regulation=[], scenarios=[], limits=["No analiza costos."],
    )
    base.update(over)
    return Ficha(**base)


def errors(f: Ficha, blocklist=None) -> list[str]:
    return validate_ficha(f, ARTS, blocklist=blocklist).errors


def test_valid_ficha_returns_ok_true_and_no_errors():
    result = validate_ficha(ficha(), ARTS)
    assert result.ok is True and result.errors == []


def test_exact_fragment_passes():
    assert errors(ficha(what_it_says=[claim(fragment="transferir recursos", key="art-2")])) == []


def test_fragment_with_different_whitespace_and_quotes_passes():
    frag = 'por objeto estabilizar el precio del "pan de batalla"'
    assert errors(ficha(what_it_says=[claim(fragment=frag)])) == []


def test_fabricated_fragment_fails():
    errs = errors(ficha(what_it_says=[claim(fragment="eliminar el subsidio al pan")]))
    assert len(errs) == 1 and "art-1" in errs[0]


def test_unknown_article_key_fails():
    errs = errors(ficha(what_it_says=[claim(key="art-9")]))
    assert len(errs) == 1 and "art-9" in errs[0]


def test_claim_without_citations_fails():
    errs = errors(ficha(affected=[Claim(text="Panaderos.", citations=[])]))
    assert len(errs) == 1 and "cita" in errs[0].lower()


def test_blocklisted_word_fails():
    errs = errors(ficha(what_it_says=[claim(text="Un cambio catastrófico para el sector.")]), blocklist=load_blocklist())
    assert len(errs) == 1 and "catastrófico" in errs[0]


def test_blocklist_matches_whole_words_only():
    assert errors(ficha(limits=["Sin dudar del texto."]), blocklist={"sin duda"}) == []
    assert errors(ficha(limits=["Sin Duda aumenta."]), blocklist={"sin duda"}) != []


def test_blocklist_checks_scenarios_and_limits():
    scen = Scenario(condition="Si el precio sube,", consequence="probablemente se transfieren recursos.",
                    citations=[Cita(article_key="art-2", fragment="transferir recursos")])
    assert len(errors(ficha(scenarios=[scen]), blocklist=load_blocklist())) == 1


def test_scenario_must_start_with_si():
    cita = [Cita(article_key="art-2", fragment="transferir recursos")]
    bad = Scenario(condition="Cuando el precio sube,", consequence="se transfieren recursos.", citations=cita)
    empty = Scenario(condition="Si el precio sube,", consequence="  ", citations=cita)
    good = Scenario(condition="Si el precio sube,", consequence="se transfieren recursos.", citations=cita)
    assert len(errors(ficha(scenarios=[bad]))) == 1
    assert len(errors(ficha(scenarios=[empty]))) == 1
    assert errors(ficha(scenarios=[good])) == []


def test_normalize_keeps_accents_and_unifies_quotes():
    assert normalize("  «Artículo»\n  ’x’ “y” ") == "\"Artículo\" 'x' \"y\""


def test_default_blocklist_has_seed_terms():
    assert {"catastrófico", "beneficioso", "perjudicial", "desastroso", "injusto",
            "probablemente", "seguramente", "sin duda"} <= load_blocklist()

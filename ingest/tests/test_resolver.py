from datetime import date

from observatorio.models import Article, Reference
from observatorio.resolve.resolver import resolve
from observatorio.resolve.sources import AmbiguousNorm, FetchedNorm

LAW_TEXT = "DECRETA:\nARTÍCULO 1.- Primero.\nARTÍCULO 5.- Quinto.\n"


class FakeSource:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error
        self.calls: list[tuple] = []

    def fetch(self, kind, number, when):
        self.calls.append((kind, number, when))
        if self.error:
            raise self.error
        return self.result


def ref(kind="LEY", number="2042", article="art-5", when=None) -> Reference:
    return Reference(origin_article_key="art-1", target_kind=kind, target_number=number, target_date=when,
                     target_article=article, target_paragraph=None, target_inciso=None, relation="cita",
                     raw=f"{kind} {number}")


def law(source="gaceta") -> FetchedNorm:
    return FetchedNorm(title="Ley N° 2042", text=LAW_TEXT, source=source, url=f"https://{source}/2042")


def seed_norm(repo, gaceta_id=500, number=789, decree_date=date(2011, 2, 5)):
    from observatorio.models import ListingEntry
    repo.upsert_norm(ListingEntry(gaceta_id=gaceta_id, kind="DS", number=number, decree_date=decree_date,
                                  published_date=decree_date, edition="1", summary="s"))
    repo.replace_articles(gaceta_id, [Article(key="art-18", kind="articulo", number="18", heading=None,
                                              chapter=None, text="t", ordinal=0)])


def test_resolves_from_own_archive(repo):
    seed_norm(repo)
    src = FakeSource(law())
    res = resolve(ref("DS", "789", "art-18"), repo, [src])
    assert (res.status, res.gaceta_id, res.cited_norm_id, res.article_found) == ("resuelta", 500, None, True)
    assert src.calls == []


def test_own_archive_with_other_date_is_not_used(repo):
    seed_norm(repo)
    src = FakeSource(None)
    res = resolve(ref("DS", "789", "art-18", when=date(1960, 1, 1)), repo, [src])
    assert res.status == "sin_resolver"
    assert src.calls == [("DS", "789", date(1960, 1, 1))]


def test_resolves_from_cited_norms_cache_without_network(repo):
    cid = repo.save_cited_norm("LEY", "2042", "Ley N° 2042", LAW_TEXT, "gaceta", "u")
    src = FakeSource(law())
    res = resolve(ref(), repo, [src])
    assert (res.status, res.cited_norm_id, res.article_found) == ("resuelta", cid, True)
    assert src.calls == []


def test_falls_back_from_gaceta_to_lexivox(repo):
    gaceta, lexi = FakeSource(None), FakeSource(law("lexivox"))
    res = resolve(ref(), repo, [gaceta, lexi])
    assert res.status == "resuelta"
    assert len(gaceta.calls) == len(lexi.calls) == 1
    assert repo.find_cited_norm("LEY", "2042")["source"] == "lexivox"


def test_unfound_norm_is_sin_resolver_and_nothing_stored(repo):
    res = resolve(ref(), repo, [FakeSource(None), FakeSource(None)])
    assert res == type(res)(status="sin_resolver", gaceta_id=None, cited_norm_id=None, article_found=None)
    assert repo.find_cited_norm("LEY", "2042") is None


def test_ambiguous_result_is_sin_resolver(repo):
    lexi = FakeSource(law("lexivox"))
    res = resolve(ref(), repo, [FakeSource(error=AmbiguousNorm("LEY 2042")), lexi])
    assert res.status == "sin_resolver"
    assert lexi.calls == []  # a later source must not guess between the candidates
    assert repo.find_cited_norm("LEY", "2042") is None


def test_article_found_false_when_article_missing(repo):
    res = resolve(ref(article="art-99"), repo, [FakeSource(law())])
    assert (res.status, res.article_found) == ("resuelta", False)


def test_article_found_none_when_reference_cites_no_article(repo):
    assert resolve(ref(article=None), repo, [FakeSource(law())]).article_found is None


def test_cpe_reference_is_sin_resolver_without_network_calls(repo):
    src = FakeSource(law())
    assert resolve(ref("CPE", "", "art-229"), repo, [src]).status == "sin_resolver"
    assert src.calls == []


def test_found_external_norm_is_stored_once(repo):
    src = FakeSource(law())
    first = resolve(ref(), repo, [src])
    second = resolve(ref(article="art-1"), repo, [src])
    assert first.cited_norm_id == second.cited_norm_id
    assert len(src.calls) == 1

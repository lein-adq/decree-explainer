"""Builds synthetic listing pages with the same markup as the real Gaceta listing."""

from datetime import date

from observatorio.models import ListingEntry

MONTHS = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
          "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]


def make_entry(number: int, gaceta_id: int | None = None, kind: str = "DS") -> ListingEntry:
    return ListingEntry(
        gaceta_id=gaceta_id or 400000 + number, kind=kind, number=number,
        decree_date=date(2026, 1, 15), published_date=date(2026, 1, 16),
        edition="2000NEC", summary=f"Resumen sintético {number}.",
    )


def card(e: ListingEntry) -> str:
    kind = "Supremo" if e.kind == "DS" else "Presidencial"
    d = e.decree_date
    return f"""
<div class="row"><div class="col-12 m-2"><div class="card h-100 card p-2 fondo-paper">
  <div class="card-body">
    <p class="card-text texto-default"> Publicado en edición: <strong><a href="/edicions/view/{e.edition}">{e.edition}</a></strong> | Fecha de Publicación: {e.published_date.isoformat()} | <i>Visitas: ( 1 )</i></p>
    <h6><b> Decreto {kind} N° {e.number} </b></h6>
    <div class="contentpaneopen"><p align="justify"><strong>{d.day:02d} DE {MONTHS[d.month - 1]} DE {d.year} .- </strong>{e.summary}</p></div>
  </div>
  <div class="card-footer"><a href="/normas/verGratis_gob/{e.gaceta_id}">Ver Norma</a></div>
</div></div></div>"""


def listing_html(entries: list[ListingEntry], page: int, total_pages: int) -> str:
    cards = "".join(card(e) for e in entries)
    total = total_pages * 50
    return (f"<html><body>P&aacute;gina {page} de {total_pages} // mostrando normas 1 - 50 // "
            f"{total} en total<p>{cards}</body></html>")

-- Synthetic data for web tests (not real decrees' analysis).
insert into norms (gaceta_id, kind, number, decree_date, published_date, edition, summary, text_status) values
  (100, 'DS', 789,  '2011-02-05', '2011-02-05', '222NEC',  'Reglamenta la Escuela de Abogados del Estado.', 'ok'),
  (200, 'DS', 5779, '2026-11-19', '2026-11-20', '2134NEC', 'Modifica el DS 5595 para agilizar la simplificación administrativa.', 'ok'),
  (300, 'DS', 5780, '2026-11-19', '2026-11-21', '2135NEC', 'Modifica el Artículo 18 del Decreto Supremo N° 789 sobre capacitación.', 'ok'),
  (400, 'DP', 5786, '2026-12-01', '2026-12-02', '2136NEC', 'Designa ministro interino de Economía.', 'ok'),
  (500, 'DP', 5787, '2026-12-01', '2026-12-02', '2136NEC', 'Designa ministra interina de Salud.', 'ok');

insert into articles (gaceta_id, key, kind, number, heading, chapter, text, ordinal) values
  (100, 'art-18', 'articulo', '18', 'CAPACITACIÓN', null, 'La Escuela capacitará a los abogados una vez al año.', 0),
  (300, 'considerando', 'considerando', '', null, null, 'Que el Artículo 229 de la Constitución Política del Estado determina la capacitación.', 0),
  (300, 'art-unico', 'articulo', 'UNICO', 'MODIFICACIÓN', null, 'Se modifica el Artículo 18 del Decreto Supremo N° 789, con el siguiente texto: «La Escuela capacitará a los abogados dos veces al año.»', 1),
  (300, 'disp-final-primera', 'disposicion', 'PRIMERA', null, null, 'El presente Decreto Supremo entra en vigencia a partir de su publicación.', 2);

insert into cited_norms (id, kind, number, title, text, source, url) values
  (1, 'LEY', '64', 'Ley N° 64', 'DECRETA:\nARTÍCULO 1.- Texto.', 'lexivox', 'https://www.lexivox.org/norms/BO-L-64.html');

insert into norm_references (origin_gaceta_id, origin_article_key, target_kind, target_number, target_date, target_article,
  target_paragraph, target_inciso, relation, raw, resolution_status, resolved_gaceta_id, resolved_cited_norm_id, article_found) values
  (300, 'art-unico', 'DS', '789', '2011-02-05', 'art-18', null, null, 'modifica', 'Artículo 18 del Decreto Supremo N° 789', 'resuelta', 100, null, true),
  (300, 'considerando', 'CPE', '', null, 'art-229', null, null, 'fundamenta', 'Artículo 229 de la Constitución', 'sin_resolver', null, null, null),
  (300, 'art-unico', 'LEY', '64', null, 'art-7', 'II', null, 'cita', 'Parágrafo II del Artículo 7 de la Ley N° 64', 'resuelta', null, 1, false),
  (200, 'art-1', 'DS', '5595', null, null, null, null, 'modifica', 'Decreto Supremo N° 5595', 'sin_resolver', null, null, null);

insert into fichas (gaceta_id, ficha, model, prompt_version, status, validation_errors, generated_at) values
  (300, '{
    "what_it_says": [{"text": "Cambia la frecuencia de la capacitación a dos veces al año.",
                      "citations": [{"article_key": "art-unico", "fragment": "dos veces al año"}]}],
    "purpose_and_mechanisms": {
      "purpose": {"text": "Capacitar a los abogados del Estado.", "citations": [{"article_key": "considerando", "fragment": "determina la capacitación"}]},
      "character": null, "scope": null, "executor": null,
      "term": null,
      "legal_framework": [{"text": "Constitución Política del Estado, Artículo 229.", "citations": [{"article_key": "considerando", "fragment": "Artículo 229 de la Constitución Política del Estado"}]}]},
    "affected": [{"text": "Abogados del Estado.", "citations": [{"article_key": "art-unico", "fragment": "abogados"}]}],
    "in_force": {"text": "Desde su publicación.", "citations": [{"article_key": "disp-final-primera", "fragment": "a partir de su publicación"}]},
    "needs_regulation": [],
    "scenarios": [{"condition": "Si la Escuela organiza dos cursos,", "consequence": "entonces cumple la frecuencia del texto.",
                   "citations": [{"article_key": "art-unico", "fragment": "dos veces al año"}]}],
    "limits": ["El texto no indica el costo de los cursos."],
    "changes": [
      {"target": "Decreto Supremo N° 789, Artículo 18", "before": "La Escuela capacitará a los abogados una vez al año.",
       "after": "La Escuela capacitará a los abogados dos veces al año.", "comparable": true},
      {"target": "Decreto Supremo N° 789, Artículo 19", "before": null, "after": null, "comparable": false}]
  }', 'claude-sonnet-5-5', '1.0', 'verificada', '[]', '2026-11-22T10:00:00Z'),
  (200, '{"what_it_says": [{"text": "TEXTO DE IA NO VERIFICADO", "citations": []}]}', 'claude-sonnet-5-5', '1.0', 'pendiente',
   '["what_it_says[0]: sin cita"]', '2026-11-21T10:00:00Z');

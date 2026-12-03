# Observatorio de Decretos — Capa 1 (ingesta, fichas y web) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un sitio público que recoge cada día los decretos de la Gaceta Oficial de Bolivia desde el DS 5503, guarda el histórico y muestra por decreto una ficha de IA objetiva, con citas verificadas contra el texto.

**Architecture:** Un paquete Python (`ingest/`) descubre, descarga, parsea y analiza decretos y escribe en Postgres; una app Next.js (`web/`) solo lee. GitHub Actions ejecuta la ingesta cada día. Las capas 2 (RAG, chat, comparador, clustering) y 3 (MCP) tienen su propio plan y quedan fuera de este.

**Tech Stack:** Python 3.12 (httpx, BeautifulSoup/lxml, pdfplumber, pytesseract, psycopg 3, pydantic 2, anthropic, pytest), Postgres 16 con pgvector (Neon Free en producción), Next.js 15 App Router + TypeScript + vitest, GitHub Actions (repositorio público), Vercel Hobby. Todo en planes gratuitos salvo la API de Claude (spec, sección 7).

**Spec:** `docs/superpowers/specs/2026-12-02-gaceta-decretos-design.md`. Diseño visual (4 pantallas, fuente `.dc.html`): `docs/design/canvas/` y https://claude.ai/artifact/Sbm7p7ruHzuzg6iGmMqSKz. Las pantallas Comparador y Chat son de la capa 2 y no se construyen aquí.

## Global Constraints

- Alcance de datos: decretos (Supremos `DS` y Presidenciales `DP`) desde el DS 5503 (17-dic-2025) hasta hoy, unos 280. La numeración de DS y DP es una sola secuencia.
- Fuente: `https://gacetaoficialdebolivia.gob.bo`. Listado `/normas/listadonor/11` (página N: `/normas/listadonor/11/page:N`, 50 normas por página, orden descendente). Texto `/normas/verGratis_gob/{id}`, Word `/normas/verGratis_gob1/{id}`, PDF `/normas/descargarNrms/{id}`. `/robots.txt` responde 404.
- Pedidos a la Gaceta espaciados (mínimo 2 s entre pedidos) y con User-Agent identificable.
- Solo los Decretos Supremos llevan ficha de IA. Los Decretos Presidenciales muestran resumen del listado, enlace al PDF y la nota "Decreto presidencial: sin análisis de IA", sin llamar a la IA.
- Toda cita de una ficha apunta a un artículo que existe y a un fragmento literal de ese artículo. Si la validación falla, la ficha no se publica (estado `pendiente`).
- Sin adjetivos valorativos, sin atribuir intención al gobierno, sin probabilidades ni predicciones. Los escenarios se escriben como supuestos condicionales ("Si ..., entonces ...").
- Cada ficha guarda modelo, versión del prompt y fecha. El prompt vive en el repositorio y es público.
- Copy fijo en toda página: banner «Sitio no oficial. El texto que rige es el publicado por la Gaceta Oficial de Bolivia.» y pie «Fuente: gacetaoficialdebolivia.gob.bo. El análisis lo genera una IA y se verifica automáticamente contra el texto del decreto. No es asesoría legal ni un sitio oficial.»
- Interfaz en español (`lang="es"`). Identificadores de código y base de datos en inglés.
- Tokens visuales (del lienzo): fondo `#F6F4EE`, tinta `#17202A`, texto secundario `#55606B`, línea `#DDD8CB`, acento `#0B5C63`, acento suave `#E3F0F0`, supuestos texto `#7A4B00` sobre `#FFF1D6`; fuentes Inter y Source Serif 4. Contraste de texto mínimo 4.5:1; controles de al menos 44 px.
- Modelo de IA configurable por entorno (`ANALYSIS_MODEL`, por defecto `claude-sonnet-5-5`). Secretos solo por entorno: `DATABASE_URL`, `ANTHROPIC_API_KEY`.
- Decisiones del constructor ya tomadas en el spec (sección 7): Python para ingesta, Postgres+pgvector en Neon Free, Next.js en Vercel Hobby, GitHub Actions con cron diario.
- Planes gratuitos (límites verificados el 2026-12-03): el repositorio es **público**, porque los runners estándar de GitHub Actions solo son gratis y sin límite de minutos en repos públicos. Neon Free tiene un tope duro de 1 GB por proyecto (al llenarse fallan las escrituras) y 100 horas de cómputo al mes. Vercel Hobby solo admite uso no comercial: sin anuncios ni cobros. El único gasto es la API de Claude. Ningún task agrega un servicio de pago sin actualizar antes el spec.

## Review Focus

1. La Gaceta responde 403, cambia su HTML o devuelve una página sin normas: debe fallar con un error claro y sin escribir datos parciales; nunca tratar "0 normas" como éxito. (Tasks 2, 4, 13)
2. PDF escaneado, vacío o corrupto: OCR cuando falta texto; si sigue ilegible, la norma queda guardada como `unreadable` sin ficha y la ingesta sigue. (Tasks 5, 13)
3. Una cita de la IA con comillas, espacios o saltos de línea distintos al original debe aceptarse; un fragmento inventado debe rechazarse. (Task 10)
4. Referencia a una norma que no se encuentra o es ambigua (misma numeración en varias fuentes): queda "sin resolver", sin inventar ni guardar texto. (Tasks 9, 16)
5. Parámetros de búsqueda mal formados (fechas inválidas, página negativa, `q` vacío o con caracteres de tsquery): la página responde sin error 500. (Task 15)

---

### Task 1: Esqueleto del repositorio, esquema de base de datos y `Repo`

**Files:**
- Create: `ingest/pyproject.toml`, `docker-compose.yml` (imagen `pgvector/pgvector:pg16`, puerto 5433), `.env.example`, `.gitignore`
- Create: `ingest/src/observatorio/models.py`, `ingest/src/observatorio/db/schema.sql`, `ingest/src/observatorio/db/repo.py`
- Test: `ingest/tests/conftest.py`, `ingest/tests/test_repo.py`

**Interfaces:**
- Produces (`models.py`, dataclasses congeladas; los demás tasks importan estos nombres exactos):
  - `ListingEntry(gaceta_id:int, kind:Literal["DS","DP"], number:int, decree_date:date, published_date:date, edition:str, summary:str)`
  - `ExtractedText(text:str, method:Literal["pdf","ocr"], page_count:int)`
  - `Article(key:str, kind:Literal["considerando","articulo","disposicion"], number:str, heading:str|None, chapter:str|None, text:str, ordinal:int)`. Claves: `considerando`, `art-1`, `art-unico`, `disp-adicional-primera`, `disp-transitoria-segunda`, `disp-abrogatoria-unica`, `disp-final-primera`.
  - `Reference(origin_article_key:str|None, target_kind:Literal["DS","DP","LEY","DL","CPE","OTRA"], target_number:str, target_date:date|None, target_article:str|None, target_paragraph:str|None, target_inciso:str|None, relation:Literal["modifica","deroga","reglamenta","fundamenta","cita"], raw:str)`
  - `Resolution(status:Literal["resuelta","sin_resolver"], gaceta_id:int|None, cited_norm_id:int|None, article_found:bool|None)`
- Produces (`Repo`, psycopg 3): `Repo(dsn:str)`, `apply_schema()`, `known_gaceta_ids()->set[int]`, `upsert_norm(e:ListingEntry)`, `set_text_status(gaceta_id:int, status:Literal["pending","ok","unreadable"])`, `save_text(gaceta_id:int, t:ExtractedText)`, `replace_articles(gaceta_id:int, arts:list[Article])`, `get_articles(gaceta_id:int)->list[Article]`, `replace_references(gaceta_id:int, items:list[tuple[Reference,Resolution]])`, `get_norm(kind:str, number:int)->dict|None`, `save_cited_norm(kind:str, number:str, title:str, text:str, source:str, url:str)->int`, `find_cited_norm(kind:str, number:str)->dict|None`, `save_ficha(gaceta_id:int, ficha:dict, *, model:str, prompt_version:str, status:Literal["verificada","pendiente"], errors:list[str])`, `ds_without_verified_ficha()->list[int]`, `counts()->dict[str,int]`, `database_size_bytes()->int` (`pg_database_size(current_database())`).
- Tablas (`schema.sql`, idempotente, con `create extension if not exists vector`): `norms(gaceta_id pk, kind, number, decree_date, published_date, edition, summary, text_status, unique(kind,number))`, `norm_texts(gaceta_id pk, raw_text, method, page_count, fetched_at)`, `articles(gaceta_id, key, kind, number, heading, chapter, text, ordinal, pk(gaceta_id,key))`, `norm_references(id, origin_gaceta_id, origin_article_key, target_kind, target_number, target_date, target_article, target_paragraph, target_inciso, relation, raw, resolution_status, resolved_gaceta_id, resolved_cited_norm_id, article_found)`, `cited_norms(id, kind, number, title, text, source, url, fetched_at, unique(kind,number))`, `fichas(gaceta_id pk, ficha jsonb, model, prompt_version, status, validation_errors jsonb, generated_at)`; índice GIN `to_tsvector('spanish', summary)` en `norms` y otro sobre `articles.text`.

- [ ] **Step 1: Escribir tests** en `test_repo.py` con `conftest.py` que crea un esquema Postgres nuevo por test: `test_upsert_norm_is_idempotent` (dos upserts, una fila), `test_known_gaceta_ids`, `test_replace_articles_roundtrip` (mismo orden `ordinal`), `test_replace_references_replaces_not_appends`, `test_save_ficha_overwrites_and_keeps_status`, `test_cited_norm_unique_by_kind_number`, `test_database_size_bytes_is_positive`.
- [ ] **Step 2:** `docker compose up -d db && pytest ingest/tests/test_repo.py -v` → Expected: FAIL (módulo inexistente).
- [ ] **Step 3: Implementar** `models.py`, `schema.sql` y `Repo`; cada método de escritura usa una transacción.
- [ ] **Step 4:** mismo comando → Expected: PASS.
- [ ] **Step 5: Commit** `feat: scaffold, schema and repo`.

### Task 2: Parser del listado y cliente de la Gaceta

**Files:**
- Create: `ingest/src/observatorio/gaceta/listing.py`, `ingest/src/observatorio/gaceta/client.py`, `ingest/scripts/capture_fixtures.py`
- Create (capturados en vivo, ver Step 1): `ingest/tests/fixtures/listing_page1.html`, `listing_page2.html`, `ds_sample.pdf`
- Test: `ingest/tests/test_listing.py`, `ingest/tests/test_client.py`

**Interfaces:**
- Produces: `ListingPage(entries:list[ListingEntry], page:int, total_pages:int, total_items:int)`; `parse_listing(html:str)->ListingPage`; `class ListingFormatError(Exception)`; `class SourceUnavailable(Exception)` con `.status:int|None` y `.url:str`.
- Produces: `GacetaClient(*, base_url:str="https://gacetaoficialdebolivia.gob.bo", min_interval_s:float=2.0, user_agent:str|None=None, http:httpx.Client|None=None, clock=time.monotonic, sleep=time.sleep)` con `listing_page(page:int)->str`, `pdf(gaceta_id:int)->bytes`, `html_text(gaceta_id:int)->str`. User-Agent por defecto `ObservatorioDecretosBot/1.0 (+{CONTACT_URL})`, leyendo `CONTACT_URL` del entorno.
- El listado muestra por norma: «Publicado en edición: 2136NEC | Fecha de Publicación: 2026-12-02», «Decreto Presidencial N° 5787» o «Decreto Supremo N° 5780», una línea «01 DE DICIEMBRE DE 2026 .- resumen» y enlaces `.../verGratis_gob/{id}`.

- [ ] **Step 1: Capturar fixtures desde una máquina con acceso a la Gaceta** con `scripts/capture_fixtures.py` (páginas 1 y 2 del listado y el PDF del DS más reciente). Si el entorno no llega a la Gaceta, detenerse y pedir los archivos al humano. Anotar en el script los valores observados el 2026-12-02: primera entrada `gaceta_id=405061`, `kind="DP"`, `number=5787`, `published_date=2026-12-02`, `edition="2136NEC"`, `decree_date=2026-12-01`; `total_items=28270`, `total_pages=566`. Los asserts usan los valores de la fixture capturada.
- [ ] **Step 2: Escribir tests:** `test_parse_listing_first_entry`, `test_parse_listing_counts_50_entries_and_meta`, `test_parse_listing_distinguishes_ds_and_dp`, `test_parse_listing_without_entries_raises_format_error` (HTML válido sin normas → `ListingFormatError`), `test_client_spaces_requests` (reloj falso: dos pedidos seguidos esperan ≥2 s), `test_client_sets_user_agent_with_contact`, `test_client_retries_3_times_then_raises_source_unavailable` (403 y timeout), `test_listing_page_url_for_page_1_and_n`.
- [ ] **Step 3:** `pytest ingest/tests/test_listing.py ingest/tests/test_client.py -v` → Expected: FAIL.
- [ ] **Step 4: Implementar** `parse_listing` (BeautifulSoup; extraer fecha del decreto desde «DD DE MES DE AAAA»; meses en español) y `GacetaClient` (reintentos con espera creciente; pedidos serializados).
- [ ] **Step 5:** mismos tests → Expected: PASS.
- [ ] **Step 6: Commit** `feat: gaceta listing parser and polite client`.

### Task 3: Prueba de alcance desde GitHub Actions (puerta de decisión)

**Files:**
- Create: `ingest/scripts/probe.py`, `.github/workflows/probe.yml`

**Interfaces:**
- Consumes: `GacetaClient.listing_page`, `parse_listing` (Task 2).

- [ ] **Step 1: Escribir `probe.py`:** pide la página 1, imprime `OK total_items=<n> first=<kind> <number>` y sale con 0; ante `SourceUnavailable` imprime estado y URL y sale con 1.
- [ ] **Step 2: Workflow `probe.yml`** con solo `workflow_dispatch`, que instala el paquete y ejecuta `python ingest/scripts/probe.py` con `CONTACT_URL` como variable.
- [ ] **Step 3:** ejecutar el workflow desde GitHub. Expected: log con `OK total_items=...`.
- [ ] **Step 4: Puerta.** Si falla con 403 o timeout desde Actions, **detener el plan** y avisar al humano: hay que decidir entre un runner propio (respaldo gratuito del spec, sección 7: VM de Oracle Cloud Always Free en una región de Sudamérica, registrada como self-hosted runner; antes de adoptarla se corre `probe.py` desde esa VM) o rehacer la fuente primaria con Lexivox. Cualquiera de las dos requiere actualizar el spec. No continuar a Task 4 en ese caso.
- [ ] **Step 5: Commit** `chore: reachability probe`.

### Task 4: Descubrimiento de normas nuevas

**Files:**
- Create: `ingest/src/observatorio/gaceta/discover.py`
- Test: `ingest/tests/test_discover.py` (con un `FakeClient` que sirve las fixtures por página)

**Interfaces:**
- Consumes: `GacetaClient.listing_page`, `parse_listing`, `ListingEntry`.
- Produces: `discover(client, *, known_ids:set[int], min_number:int|None=None, max_pages:int=600)->list[ListingEntry]` (más nuevas primero) y `class DiscoveryError(Exception)`.
- Regla: recorre páginas desde la 1; descarta entradas con `number < min_number`; se detiene en la primera página que contiene un `gaceta_id` ya conocido (devuelve solo lo anterior) o cuando todas las entradas de una página están por debajo de `min_number`.

- [ ] **Step 1: Tests:** `test_daily_stops_at_first_known_id`, `test_backfill_stops_below_min_number_and_excludes_older`, `test_no_new_entries_returns_empty_list`, `test_max_pages_guard_raises_discovery_error`, `test_fetch_failure_midway_raises_and_returns_nothing` (fallo en la página 2 → excepción, sin resultado parcial).
- [ ] **Step 2:** `pytest ingest/tests/test_discover.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `discover` según la regla.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: incremental discovery`.

### Task 5: Extracción de texto del PDF con OCR de respaldo

**Files:**
- Create: `ingest/src/observatorio/extract/text.py`
- Test: `ingest/tests/test_extract_text.py`; fixtures `ingest/tests/fixtures/ds_sample.pdf` (Task 2) y un PDF de solo imagen generado dentro del test.

**Interfaces:**
- Consumes: `ExtractedText`.
- Produces: `extract_text(pdf:bytes, *, min_chars_per_page:int=200)->ExtractedText` y `class UnreadablePdf(Exception)`.
- Usa pdfplumber; si el promedio de caracteres por página es menor que `min_chars_per_page`, aplica OCR (tesseract, idioma `spa`) y marca `method="ocr"`. Elimina los pies repetidos «TEXTO DE CONSULTA» y «Gaceta Oficial de Bolivia — Derechos Reservados © AAAA».

- [ ] **Step 1: Tests:** `test_text_pdf_uses_pdf_method_and_contains_decreto_supremo`, `test_footer_lines_are_removed`, `test_image_only_pdf_falls_back_to_ocr` (genera un PDF con una imagen que contiene «DECRETO SUPREMO»), `test_corrupt_bytes_raise_unreadable_pdf`, `test_pdf_with_no_text_and_blank_ocr_raises_unreadable_pdf`.
- [ ] **Step 2:** `pytest ingest/tests/test_extract_text.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `extract_text` (requiere `tesseract-ocr` y `tesseract-ocr-spa` en el sistema).
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Decisión pendiente del spec:** comparar en las fixtures el texto de `html_text(id)` frente al del PDF y anotar en `README.md`, sección "Decisiones", cuál se usa como fuente principal y por qué (3 líneas). Si el HTML es mejor, `extract_text` sigue como respaldo.
- [ ] **Step 6: Commit** `feat: pdf text extraction with ocr fallback`.

### Task 6: Estructura del decreto (considerandos, artículos, disposiciones)

**Files:**
- Create: `ingest/src/observatorio/parse/structure.py`
- Test: `ingest/tests/test_structure.py`; fixtures de texto en `ingest/tests/fixtures/text_*.txt` (extraídas de decretos reales: uno con TÍTULO/CAPÍTULO como el DS 5503, uno simple, uno con «ARTÍCULO ÚNICO»).

**Interfaces:**
- Consumes: `Article`.
- Produces: `parse_structure(text:str)->list[Article]`: primero el artículo `considerando`, luego artículos y disposiciones en orden (`ordinal` desde 0), con `chapter` tomado del último encabezado `CAPÍTULO ...`. Reconoce `ARTÍCULO 1.- (OBJETO).`, `ARTÍCULO ÚNICO.-`, `DISPOSICIONES ADICIONALES|TRANSITORIAS|ABROGATORIAS Y DEROGATORIAS|FINALES` con `DISPOSICIÓN ... PRIMERA|SEGUNDA|ÚNICA`. Los parágrafos (`I.`, `II.`) e incisos (`a)`) quedan dentro de `text`. Se descarta el bloque de firmas desde «Es dado en el Palacio de Gobierno».

- [ ] **Step 1: Tests:** `test_keys_for_numbered_articles` (`art-1`, `art-2`, heading «OBJETO»), `test_articulo_unico_key_is_art_unico`, `test_disposiciones_get_typed_keys` (`disp-adicional-primera`, `disp-abrogatoria-unica`), `test_chapter_is_carried_to_following_articles`, `test_considerando_is_first_and_signature_block_is_dropped`, `test_decree_without_considerando_still_parses`, `test_paragraphs_stay_inside_article_text`.
- [ ] **Step 2:** `pytest ingest/tests/test_structure.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `parse_structure` (expresiones regulares sobre líneas; sin IA).
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: decree structure parser`.

### Task 7: Extracción de referencias a otras normas (reglas)

**Files:**
- Create: `ingest/src/observatorio/parse/references.py`
- Test: `ingest/tests/test_references.py`

**Interfaces:**
- Consumes: `Article`, `Reference`.
- Produces: `extract_references(articles:list[Article])->list[Reference]`. Normaliza números sin ceros a la izquierda (`0789`→`789`), clasifica `relation` por el verbo de la oración (modifica/deroga o abroga/reglamenta; en el artículo `considerando`, `fundamenta`; si no, `cita`), reconoce `Artículo N`, `Parágrafo ROMANO`, `inciso x)`, `Disposición Adicional Quinta` (→ `target_article="disp-adicional-quinta"`), `Artículo Único` (→ `art-unico`), listas «Decretos Supremos N° A, de ... y N° B, de ...» y la `Constitución Política del Estado` (`target_kind="CPE"`, `target_number=""`). Sin duplicados idénticos.

- [ ] **Step 1: Tests** con cadenas reales: `test_modifies_article_of_ds_with_leading_zero` («Modifica el Artículo 18 del Decreto Supremo N° 0789, de 5 de febrero de 2011, modificado por la Disposición Adicional Tercera del Decreto Supremo N° 2739, de 20 de abril de 2016.» → DS 789 art `art-18` relación `modifica` y DS 2739 art `disp-adicional-tercera` relación `cita`, fecha 2016-04-20), `test_plural_list_yields_one_reference_per_decree` («… Disposición Adicional Quinta del Decreto Supremo N° 5652, de 9 de julio de 2026, modificado por el Artículo Único de los Decretos Supremos N° 5683, de 27 de agosto de 2026 y N° 5705, de 14 de septiembre de 2026» → 5652, 5683 y 5705, estos dos con `art-unico`), `test_ley_with_paragraph_and_article` («Parágrafo II del Artículo 5 de la Ley N° 2042, de 21 de diciembre de 1999»), `test_constitution_reference`, `test_considerando_relation_is_fundamenta`, `test_deroga_verb`, `test_duplicates_removed`, `test_text_without_references_returns_empty_list`.
- [ ] **Step 2:** `pytest ingest/tests/test_references.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `extract_references` con expresiones regulares; sin red ni IA.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: rule-based reference extraction`.

### Task 8: Cliente LLM y verificación de referencias por IA

**Files:**
- Create: `ingest/src/observatorio/llm.py`, `ingest/src/observatorio/parse/verify_references.py`
- Test: `ingest/tests/test_llm.py`, `ingest/tests/test_verify_references.py`

**Interfaces:**
- Produces: `class LLM(Protocol)` con `complete_json(self, *, system:str, user:str, schema:dict, max_tokens:int=4096)->dict`; `class LLMError(Exception)`; `AnthropicLLM(model:str|None=None)` (modelo por `ANALYSIS_MODEL`; fuerza salida JSON por herramienta con el `schema`; reintenta una vez ante error transitorio y luego lanza `LLMError`); `FakeLLM(responses:list[dict])` en `tests/` que registra `.calls`.
- Produces: `verify_references(refs:list[Reference], articles:list[Article], llm:LLM)->list[Reference]`. La IA recibe el texto del artículo y las referencias candidatas y devuelve por cada una `{keep:bool, relation:str}`; la función aplica solo eso.

- [ ] **Step 1: Tests:** `test_drops_reference_marked_keep_false`, `test_relabels_relation`, `test_never_adds_references_not_in_input` (la IA devuelve un índice inexistente → se ignora), `test_llm_error_propagates`, `test_anthropic_llm_sends_schema_as_forced_tool` (cliente HTTP simulado; assert sobre el cuerpo de la petición).
- [ ] **Step 2:** `pytest ingest/tests/test_llm.py ingest/tests/test_verify_references.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** ambos módulos.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: llm client and reference verification`.

### Task 9: Resolución de referencias (un salto) y texto de la norma citada

**Files:**
- Create: `ingest/src/observatorio/resolve/sources.py`, `ingest/src/observatorio/resolve/resolver.py`
- Test: `ingest/tests/test_resolver.py`, `ingest/tests/test_sources.py`; fixtures de la búsqueda de la Gaceta y de una página de Lexivox en `ingest/tests/fixtures/`

**Interfaces:**
- Consumes: `Reference`, `Resolution`, `Repo.get_norm`, `Repo.find_cited_norm`, `Repo.save_cited_norm`, `Repo.get_articles`, `parse_structure`.
- Produces: `FetchedNorm(title:str, text:str, source:Literal["gaceta","lexivox"], url:str)`; `class NormSource(Protocol)` con `fetch(kind:str, number:str, date:date|None)->FetchedNorm|None`; `GacetaSearchSource(client:GacetaClient)` y `LexivoxSource(http:httpx.Client)`; `resolve(ref:Reference, repo:Repo, sources:list[NormSource])->Resolution`.
- Orden: (1) nuestro archivo (`norms`), (2) `cited_norms` ya guardado, (3) cada fuente en orden Gaceta → Lexivox. Si encuentra una norma citada fuera del archivo, guarda su texto con `save_cited_norm`. `article_found` indica si `target_article` existe en el texto resuelto (`None` si la referencia no cita artículo).
- Lexivox: `https://www.lexivox.org/norms/BO-DS-{number}.html` para decretos y `.../BO-L-{number}.html` para leyes.

- [ ] **Step 1: Spike (antes de los tests):** con el navegador, inspeccionar los formularios de búsqueda de la Gaceta (`/normas/busqueda`, `/normas/busquedag1`, `/normas/busquedaAvanzada`), documentar en `README.md` la URL y los parámetros que buscan por tipo y número, y guardar una respuesta como fixture.
- [ ] **Step 2: Tests:** `test_resolves_from_own_archive`, `test_resolves_from_cited_norms_cache_without_network`, `test_falls_back_from_gaceta_to_lexivox` (fuentes falsas), `test_unfound_norm_is_sin_resolver_and_nothing_stored`, `test_ambiguous_result_is_sin_resolver` (dos resultados con el mismo número → no se elige uno), `test_article_found_false_when_article_missing`, `test_cpe_reference_is_sin_resolver_without_network_calls`, `test_found_external_norm_is_stored_once`.
- [ ] **Step 3:** `pytest ingest/tests/test_resolver.py ingest/tests/test_sources.py -v` → Expected: FAIL.
- [ ] **Step 4: Implementar** fuentes y `resolve`. No recorre más de un salto.
- [ ] **Step 5:** mismos tests → Expected: PASS.
- [ ] **Step 6: Commit** `feat: one-hop reference resolution`.

### Task 10: Esquema de la ficha y validador

**Files:**
- Create: `ingest/src/observatorio/analysis/schema.py`, `ingest/src/observatorio/analysis/validate.py`, `ingest/src/observatorio/analysis/neutrality_terms.txt`
- Test: `ingest/tests/test_validate.py`

**Interfaces:**
- Produces (pydantic 2, claves en inglés): `Cita(article_key:str, fragment:str)`; `Claim(text:str, citations:list[Cita])`; `Scenario(condition:str, consequence:str, citations:list[Cita])`; `Purpose(purpose:Claim|None, character:Claim|None, scope:Claim|None, executor:Claim|None, term:Claim|None, legal_framework:list[Claim])`; `Change(target:str, before:str|None, after:str|None, comparable:bool)`; `Ficha(what_it_says:list[Claim], purpose_and_mechanisms:Purpose, affected:list[Claim], in_force:Claim|None, needs_regulation:list[Claim], scenarios:list[Scenario], limits:list[str], changes:list[Change]=[])`.
- Produces: `normalize(s:str)->str` (colapsa espacios y saltos de línea, unifica `«» “” ""` y `’ '`, quita espacios en los bordes; conserva tildes); `ValidationResult(ok:bool, errors:list[str])`; `validate_ficha(ficha:Ficha, articles:list[Article], *, blocklist:set[str]|None=None)->ValidationResult`; `load_blocklist()->set[str]` desde `neutrality_terms.txt`.
- Reglas: cada `Claim` tiene ≥1 cita; `article_key` existe; `normalize(fragment)` es subcadena de `normalize(text del artículo)`; el texto libre (claims, escenarios, límites) no contiene términos del `blocklist` (palabra completa, sin distinguir mayúsculas); `Scenario.condition` empieza por «Si » y `consequence` no está vacío. El archivo de términos arranca con valoraciones (`catastrófico`, `beneficioso`, `perjudicial`, `desastroso`, `injusto`) y marcas de probabilidad (`probablemente`, `seguramente`, `sin duda`); el constructor puede ampliarlo.

- [ ] **Step 1: Tests:** `test_exact_fragment_passes`, `test_fragment_with_different_whitespace_and_quotes_passes` (el original tiene salto de línea y comillas `«»`; el fragmento usa espacio y `"`), `test_fabricated_fragment_fails`, `test_unknown_article_key_fails`, `test_claim_without_citations_fails`, `test_blocklisted_word_fails` (`catastrófico`), `test_blocklist_matches_whole_words_only`, `test_scenario_must_start_with_si`, `test_valid_ficha_returns_ok_true_and_no_errors`.
- [ ] **Step 2:** `pytest ingest/tests/test_validate.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** esquema, `normalize`, `load_blocklist` y `validate_ficha`.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: ficha schema and grounding validator`.

### Task 11: Generación de la ficha con IA

**Files:**
- Create: `ingest/src/observatorio/analysis/generate.py`, `ingest/prompts/ficha_v1.md`
- Test: `ingest/tests/test_generate.py`

**Interfaces:**
- Consumes: `LLM`, `Ficha`, `validate_ficha`, `load_blocklist`, `Article`, `ListingEntry`.
- Produces: `PROMPT_VERSION = "1.0"`; `GenerationResult(ficha:Ficha|None, status:Literal["verificada","pendiente"], errors:list[str], prompt_version:str, attempts:int)`; `generate_ficha(entry:ListingEntry, articles:list[Article], llm:LLM, *, max_attempts:int=2)->GenerationResult`.
- `ficha_v1.md` contiene, en español, las reglas del spec: citar artículo y fragmento literal; separar lo que dice el texto de los escenarios; escenarios solo como «Si ..., entonces ...»; sin adjetivos valorativos, sin intención atribuida, sin probabilidades; «finalidad declarada» solo con lo que expresa el texto; si el texto no dice algo, ponerlo en `limits`. El campo `changes` lo calcula el pipeline (Task 12), no la IA.
- Si la validación falla, reintenta una vez incluyendo los errores en el mensaje; si vuelve a fallar, devuelve `status="pendiente"` con la última ficha y los errores.

- [ ] **Step 1: Tests (FakeLLM):** `test_valid_first_attempt_is_verificada`, `test_invalid_then_valid_is_verificada_and_second_prompt_contains_first_errors`, `test_two_invalid_attempts_are_pendiente_with_errors`, `test_prompt_includes_all_article_keys_and_texts`, `test_llm_error_propagates_without_result`.
- [ ] **Step 2:** `pytest ingest/tests/test_generate.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `generate_ficha` y escribir `ficha_v1.md`.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: ficha generation with validation loop`.

### Task 12: "Qué cambia" por comparación de textos

**Files:**
- Create: `ingest/src/observatorio/analysis/changes.py`
- Test: `ingest/tests/test_changes.py` (textos sintéticos, rotulados como tales)

**Interfaces:**
- Consumes: `Article`, `Reference`, `Resolution`, `Change`, `Repo.get_articles`, `Repo.find_cited_norm`, `parse_structure`.
- Produces: `compute_changes(articles:list[Article], items:list[tuple[Reference,Resolution]], repo:Repo)->list[Change]`. Para cada referencia con `relation="modifica"`, resuelta y con `target_article`: `after` es el texto que el artículo de origen introduce (tras «con el siguiente texto:» o entre `«»`/comillas); `before` es el artículo citado en la norma resuelta. Si no se puede aislar alguno de los dos, devuelve `Change(comparable=False, before=None, after=None)`; nunca se rellena con IA.

- [ ] **Step 1: Tests:** `test_modification_with_quoted_new_text_is_comparable`, `test_before_comes_from_target_article`, `test_missing_target_article_is_not_comparable`, `test_modifica_without_new_text_is_not_comparable`, `test_non_modifica_relations_produce_no_change`, `test_unresolved_reference_produces_no_change`.
- [ ] **Step 2:** `pytest ingest/tests/test_changes.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `compute_changes` con reglas de texto.
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat: textual change computation`.

### Task 13: Orquestación, CLI y estado

**Files:**
- Create: `ingest/src/observatorio/pipeline.py`, `ingest/src/observatorio/cli.py`, `ingest/src/observatorio/__main__.py`
- Test: `ingest/tests/test_pipeline.py`

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: `process_entry(entry:ListingEntry, *, client, repo:Repo, llm:LLM, sources:list[NormSource])->None`; `run_daily(*, client, repo, llm, sources)->int` y `run_backfill(*, from_number:int=5503, client, repo, llm, sources)->int` (devuelven el código de salida: 0 si todo salió bien, 1 si alguna norma falló); CLI `python -m observatorio daily|backfill [--from-number N]|status [--reverify]` y la bandera `--dry-run` en `daily` y `backfill` (solo descubre e imprime).
- Orden por norma, en una transacción: `upsert_norm` → PDF → `extract_text` → `parse_structure` → `extract_references` → (solo DS) `verify_references` → `resolve` → (solo DS) `compute_changes` → (solo DS) `generate_ficha` → persistir. Se procesa de la más antigua a la más nueva. `DP` no llama a la IA. `UnreadablePdf` deja `text_status="unreadable"`, sin ficha, y sigue con las demás. Una norma con ficha `verificada` no vuelve a llamar a la IA. Si `discover` falla, no se escribe nada y el código de salida es 1. `status` imprime conteos (normas, DS con ficha verificada y pendiente, `unreadable`, referencias sin resolver) y el tamaño de la base frente a `DB_SIZE_LIMIT_MB` (por defecto 1024, el tope de Neon Free), con la línea `AVISO: base al {p} % del límite` cuando pasa el 80 %; `--reverify` vuelve a validar todas las fichas guardadas contra sus artículos y sale con 1 si alguna falla.

- [ ] **Step 1: Tests (fakes y BD de prueba):** `test_ds_happy_path_persists_everything`, `test_dp_never_calls_llm`, `test_unreadable_pdf_saved_without_ficha_and_run_continues`, `test_rerun_is_idempotent_and_skips_verified_ficha_llm_call`, `test_one_failing_entry_does_not_block_others_and_exit_code_is_1`, `test_discovery_failure_writes_nothing_and_exits_1`, `test_processes_oldest_first`, `test_status_reverify_fails_when_stored_citation_no_longer_matches`, `test_status_warns_above_80_percent_of_db_size_limit`, `test_dry_run_writes_nothing`.
- [ ] **Step 2:** `pytest ingest/tests/test_pipeline.py -v` → Expected: FAIL.
- [ ] **Step 3: Implementar** `process_entry`, `run_daily`, `run_backfill` y la CLI (argparse).
- [ ] **Step 4:** `pytest ingest -v` → Expected: todos PASS.
- [ ] **Step 5: Carga inicial real:** con `.env` configurado, `python -m observatorio backfill --from-number 5503 --dry-run` (verifica el conteo, unos 280), luego sin `--dry-run`, y `python -m observatorio status --reverify` → Expected: exit 0 y ninguna ficha `verificada` con citas inválidas.
- [ ] **Step 6: Commit** `feat: pipeline, cli and status`.

### Task 14: Base de la web (tokens, layout, capa de datos)

**Files:**
- Create: `web/` (Next.js 15, App Router, TypeScript, vitest), `web/src/styles/tokens.css`, `web/src/app/layout.tsx`, `web/src/components/{UnofficialBanner,SiteHeader,SiteFooter}.tsx`, `web/src/lib/db.ts`, `web/src/lib/queries.ts`, `web/test/seed.sql`
- Test: `web/test/queries.test.ts`, `web/test/layout.test.tsx`

**Interfaces:**
- Produces (`queries.ts`, lee con `DATABASE_URL_READONLY`):
  - `NormSummary = { kind:"DS"|"DP"; number:number; slug:string; decreeDate:string; publishedDate:string; edition:string; summary:string; fichaStatus:"verificada"|"pendiente"|null; modifies:string[] }` (`slug` = `ds-5775`)
  - `NormDetail = NormSummary & { articles: {key:string; kind:string; number:string; heading:string|null; chapter:string|null; text:string}[]; ficha: Ficha|null; fichaMeta:{model:string; promptVersion:string; generatedAt:string}|null; cites: RefView[]; citedBy: RefView[]; pdfUrl:string }` (`ficha` solo si `verificada`)
  - `RefView = { label:string; article:string|null; status:"resuelta"|"sin_resolver"; articleFound:boolean|null; slug:string|null }`
  - `getLatestNorms(opts:{kind?:"DS"|"DP"; limit:number}): Promise<NormSummary[]>`, `getNorm(kind:"DS"|"DP", number:number): Promise<NormDetail|null>`, `searchNorms(opts:{q?:string; from?:string; to?:string; kind?:"DS"|"DP"; page:number}): Promise<{items:NormSummary[]; total:number; pageSize:50}>`, `getFreshness(): Promise<{lastPublished:string|null}>`.
- Tipos TS en `web/src/lib/types.ts` que reflejan exactamente `Ficha`, `Claim`, `Cita`, `Scenario`, `Purpose` y `Change` de Task 10 (mismos nombres de campo; son el contrato del JSON guardado en `fichas.ficha`).
- Layout: banner y pie con el copy fijo, cabecera con Inicio, Archivo y Acerca de (sin Comparar ni Preguntar en esta capa), `<html lang="es">`, fuentes Inter y Source Serif 4, tokens en `tokens.css`.

- [ ] **Step 1: Tests:** `test_getLatestNorms_orders_by_published_desc_and_filters_kind`, `test_getNorm_returns_ficha_only_when_verificada`, `test_getNorm_unknown_returns_null`, `test_searchNorms_digits_match_number_first`, `test_layout_renders_banner_and_footer_copy_exactly` (los dos textos fijos), `test_header_has_no_layer2_links`. `seed.sql` con 3 DS (uno `verificada`, uno `pendiente`, uno sin ficha) y 2 DP.
- [ ] **Step 2:** `cd web && npx vitest run` → Expected: FAIL.
- [ ] **Step 3: Implementar** scaffolding, tokens, layout y consultas (SQL parametrizado; rol de solo lectura).
- [ ] **Step 4:** mismo comando → Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): foundation, tokens and queries`.

### Task 15: Inicio y Archivo

**Files:**
- Create: `web/src/app/page.tsx`, `web/src/app/archivo/page.tsx`, `web/src/components/{NormCard,SearchForm,Pagination}.tsx`
- Test: `web/test/home.test.tsx`, `web/test/archive.test.tsx`

**Interfaces:**
- Consumes: `getLatestNorms`, `searchNorms`, `getFreshness`, `NormSummary`.
- Produce, según la pantalla 1 del lienzo (`docs/design/canvas/Main.dc.html`): título «Qué dice cada decreto, con el texto a la vista», buscador que envía a `/archivo`, filtros Todos / Decretos Supremos / Decretos Presidenciales (enlaces con `?kind=`), lista de tarjetas (etiqueta, N.º, fecha, estado «Ficha verificada» o «Ficha pendiente de verificación», resumen, chips «Modifica: …»), panel «Cómo leer cada ficha» y panel de presidenciales con el texto «Entre el {d1} y el {d2} se publicaron {n} decretos presidenciales. No llevan análisis de IA.» (últimos 14 días). Línea «Última actualización: {fecha} · Edición {edición}». `/archivo`: parámetros `q`, `from`, `to`, `kind`, `page`; 50 por página; sin resultados: «No se encontraron decretos.»
- `revalidate = 600`.

- [ ] **Step 1: Tests:** `test_norm_card_shows_verified_and_pending_chips`, `test_norm_card_without_ficha_shows_no_chip`, `test_home_presidential_panel_counts_last_14_days`, `test_archive_empty_result_message`, `test_archive_ignores_invalid_dates_and_negative_page_without_error`, `test_archive_q_with_tsquery_special_characters_does_not_error` (`q = "a & | ! ("`), `test_archive_digits_query_lists_exact_number_first`, `test_pagination_links_keep_filters`.
- [ ] **Step 2:** `cd web && npx vitest run test/home.test.tsx test/archive.test.tsx` → Expected: FAIL.
- [ ] **Step 3: Implementar** páginas y componentes (componentes de servidor; formularios GET; parámetros saneados con valores por defecto).
- [ ] **Step 4:** mismos tests → Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): home and archive`.

### Task 16: Página del decreto y «Acerca de»

**Files:**
- Create: `web/src/app/decreto/[slug]/page.tsx`, `web/src/app/acerca/page.tsx`, `web/src/components/{FichaView,TextoOficial,RefList}.tsx`
- Test: `web/test/decree.test.tsx`

**Interfaces:**
- Consumes: `getNorm`, `NormDetail`, `Ficha`, `RefView`.
- Produce, según la pantalla 2 del lienzo (`docs/design/canvas/Decreto.dc.html`), sin los paneles «Temas similares» ni «Comparar con antecedentes»:
  - Cabecera: etiqueta, fecha, edición, N.º, línea «Ficha verificada: las citas coinciden con el texto», generada el y versión del prompt, enlace al PDF oficial.
  - `FichaView`: «Qué dice» (cada punto con chip de cita y fragmento), «Finalidad declarada y mecanismos», «Qué cambia, cuándo rige y qué falta» (bloque de diferencias con `−`/`+`; si `comparable=false`: «No se pudo comparar el texto con la norma anterior.»), «Lo que podría ocurrir» (bloque ámbar con «Supuestos que dependen de cómo se aplique el decreto. No son predicciones.») y «Lo que el texto no permite saber».
  - `TextoOficial`: considerandos y artículos con ancla `id="art-{key}"`; el chip de cada cita enlaza a `#art-{key}` y el artículo apuntado se resalta con `:target`.
  - `RefList`: «Normas que cita» (chip «sin resolver» punteado cuando corresponde; aviso «artículo no encontrado» si `articleFound=false`) y «Normas que lo citan».
  - Ficha `pendiente`: «Ficha pendiente de verificación» sin contenido de IA. `DP`: resumen del listado, enlace al PDF y «Decreto presidencial: sin análisis de IA».
  - Slug inexistente o mal formado: `notFound()`.
  - `/acerca`: método en 4 párrafos cortos (de dónde salen los textos, qué hace la IA, cómo se verifican las citas, qué no hace el sitio) con el contenido del spec, secciones 5.3 y "Qué no hace".

- [ ] **Step 1: Tests:** `test_ficha_view_renders_all_sections_in_order`, `test_scenarios_block_has_not_predictions_caption`, `test_citation_chip_links_to_article_anchor`, `test_unresolved_reference_chip_and_article_not_found_notice`, `test_non_comparable_change_shows_notice`, `test_pending_ficha_hides_ai_content`, `test_dp_page_shows_template_and_no_ficha`, `test_unknown_slug_is_not_found`.
- [ ] **Step 2:** `cd web && npx vitest run test/decree.test.tsx` → Expected: FAIL.
- [ ] **Step 3: Implementar** página, componentes y `/acerca`. Revisar contraste (≥4.5:1) y navegación por teclado (enlaces y botones reales).
- [ ] **Step 4:** mismo comando y luego `npm run build` → Expected: PASS y build correcto.
- [ ] **Step 5: Commit** `feat(web): decree page and about`.

### Task 17: Automatización diaria, CI, despliegue y runbook

**Files:**
- Create: `.github/workflows/ingest-daily.yml`, `.github/workflows/ci.yml`, `README.md` (runbook; ya contiene "Decisiones" de las Tasks 5 y 9)
- Modify: `ingest/src/observatorio/cli.py` (solo si falta alguna bandera usada por el workflow)

**Interfaces:**
- Consumes: CLI de Task 13; secretos de repositorio `DATABASE_URL`, `ANTHROPIC_API_KEY`; variables `ANALYSIS_MODEL`, `CONTACT_URL`.

- [ ] **Step 1: `ci.yml`** (en cada push y PR): levanta Postgres con pgvector como servicio, instala `tesseract-ocr` y `tesseract-ocr-spa`, ejecuta `pytest ingest`, `npx vitest run` y `npm run build` en `web/`.
- [ ] **Step 2: `ingest-daily.yml`:** `schedule: cron "0 11 * * *"` (07:00 en La Paz) y `workflow_dispatch`; instala dependencias del sistema y del paquete; ejecuta `python -m observatorio daily`; falla (y notifica por el mecanismo por defecto de GitHub) si el código de salida es 1. Añadir un paso final `python -m observatorio status --reverify`.
- [ ] **Step 3: Despliegue en planes gratuitos:** confirmar que el repositorio de GitHub es público (si no, los workflows consumen minutos medidos); proyecto en Neon Free (extensión `vector`, rol de solo lectura para la web); proyecto en Vercel Hobby apuntando a `web/` con `DATABASE_URL_READONLY` y `NEXT_PUBLIC_SITE_URL`; ejecutar `apply_schema` una vez. No activar opciones de pago en ninguno de los tres.
- [ ] **Step 4: Runbook en `README.md`:** variables, carga inicial (`backfill --from-number 5503`), cómo relanzar un día fallido, cómo leer `status`, qué hacer si la Gaceta cambia su HTML (actualizar fixtures y `parse_listing`), cómo ampliar `neutrality_terms.txt`, y una sección «Planes gratuitos» con los límites de la sección 7 del spec, la fecha en que se verificaron y qué hacer si `status` avisa que la base pasa el 80 % de su tope.
- [ ] **Step 5: Verificar criterios del spec (sección 9):** (a) lanzar `ingest-daily` manualmente y confirmar que un decreto nuevo aparece en la web; (b) `status --reverify` → exit 0; (c) el conteo de normas desde el DS 5503 coincide con el listado de la Gaceta; (d) abrir un DS sin formación legal y comprobar que la ficha se lee en menos de un minuto.
- [ ] **Step 6: Commit** `ci: daily ingest, ci and runbook`.

---

## Self-review (hecho)

- **Cobertura del spec:** ingesta diaria y backfill (T4, T13), archivo (T1, T15), texto y OCR (T5), estructura con capítulos y disposiciones (T6), grafo de referencias con verificación y resolución de un salto (T7–T9), ficha con citas validadas y neutralidad (T10–T11), "qué cambia" por diff (T12), presidenciales sin IA (T13, T16), web (T14–T16), automatización y criterios de éxito (T17). Fuera por diseño: embeddings, clustering, chat, comparador y MCP (capas 2 y 3).
- **Cambio frente al spec (mío):** no se crea ficha "por plantilla" para presidenciales; se muestra su resumen del listado, sin fila en `fichas`. Mismo efecto para el usuario, menos código.
- **Consistencia de tipos:** `ListingEntry`, `Article`, `Reference`, `Resolution`, `ExtractedText` se definen una vez (T1) y se usan con los mismos nombres; `Ficha`/`Change` se definen en T10 y se consumen en T11, T12, T13 y T14.
- **Puerta abierta:** T3 puede detener el plan si la Gaceta bloquea a GitHub Actions.

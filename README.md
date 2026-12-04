# Observatorio de Decretos de Bolivia

Decretos de la Gaceta Oficial de Bolivia, con una ficha de IA por decreto cuyas citas se verifican contra el texto.
Diseño: `docs/superpowers/specs/2026-12-02-gaceta-decretos-design.md`. Plan de la capa 1: `docs/superpowers/plans/2026-12-03-capa1-ingesta-y-web.md`.

## Estructura

- `ingest/`: paquete Python `observatorio` (descubrimiento, PDF/OCR, estructura, referencias, resolución, fichas, CLI).
- `web/`: Next.js 15 (App Router). Lee la base con un rol de solo lectura.
- `.github/workflows/`: `ci.yml` (pruebas y build en cada push/PR), `ingest-daily.yml` (ingesta diaria), `probe.yml` (prueba de acceso a la Gaceta).

## Desarrollo local

```bash
docker compose up -d db                     # Postgres 16 + pgvector en el puerto 5433
cd ingest && uv venv && uv pip install -e '.[dev]' && .venv/bin/pytest -q
cd web && npm ci && npx vitest run && npm run dev
```

Para el OCR hace falta Tesseract con el idioma `spa` (`brew install tesseract tesseract-lang` o `apt install tesseract-ocr tesseract-ocr-spa`).

## Runbook

### Variables

| Variable | Dónde | Para qué |
|---|---|---|
| `DATABASE_URL` | `.env` local; secreto del repositorio | Escritura de la ingesta (Neon, rol propietario). |
| `DATABASE_URL_READONLY` | `.env` local; Vercel | Lectura de la web (rol `web_readonly`). |
| `CLOUDFLARE_ACCOUNT_ID` | `.env` local; secreto del repositorio | Cuenta de Cloudflare para Workers AI (fichas y verificación de referencias). |
| `CLOUDFLARE_API_TOKEN` | `.env` local; secreto del repositorio | Token de API con el permiso *Workers AI: Read* (plantilla «Workers AI» del panel). |
| `ANALYSIS_MODEL` | variable del repositorio | Modelo de Workers AI (por defecto `@cf/google/gemma-4-26b-a4b-it`). Tiene que estar disponible en el plan gratuito. |
| `CONTACT_URL` | variable del repositorio | Se añade al User-Agent `ObservatorioDecretosBot/1.0 (+URL)`. Una URL de contacto del proyecto, no un correo personal. |
| `DB_SIZE_LIMIT_MB` | variable del repositorio | Tope de la base para el aviso de `status` (por defecto 1024, el de Neon Free). |
| `NEXT_PUBLIC_SITE_URL` | Vercel | URL pública del sitio. |

La CLI lee un `.env` en el directorio actual (las variables reales tienen prioridad). Ver `.env.example`.

### Comandos

```bash
python -m observatorio backfill --from-number 5503 --dry-run   # solo lista lo que procesaría (≈287 normas el 2026-12-03)
python -m observatorio backfill --from-number 5503             # carga inicial (llama a la IA por cada DS)
python -m observatorio daily                                    # normas nuevas + reintento de las incompletas
python -m observatorio status [--reverify]
```

Cada norma se guarda en una transacción. Una norma que falla queda en `text_status = 'pending'` y el siguiente `daily` la reintenta. Una norma completa (texto `ok` y ficha `verificada`, o DP con texto `ok`) no se vuelve a procesar ni llama a la IA. Las ilegibles (`unreadable`) no se reintentan solas.

### Carga inicial

1. Aplicar el esquema una vez: `python -m observatorio status` (cualquier comando lo aplica; es idempotente).
2. `backfill --from-number 5503 --dry-run` y comparar el total con el listado de la Gaceta.
3. `backfill --from-number 5503`. Si sale con código 1, revisar los `FALLO …` en la salida de error y relanzar: solo se reprocesan las normas incompletas.
   Conviene lanzarlo en GitHub y no en una laptop, que al suspenderse congela las llamadas: Actions → `ingest-daily` → *Run workflow* con `mode = backfill` (hasta 6 h). Si la cuota diaria de IA se agota, relanzarlo al día siguiente.
4. `status --reverify` debe salir con 0.

### Relanzar un día fallido

En GitHub: Actions → `ingest-daily` → *Run workflow*. Como `daily` reintenta las normas `pending` y los DS sin ficha verificada, no hace falta indicar la fecha. Si falló el descubrimiento (la Gaceta no respondió), no se escribió nada; basta con relanzar.

### Leer `status`

```
normas: 287
DS con ficha verificada: 160
DS con ficha pendiente: 5        ← la IA no pasó la verificación dos veces; daily las reintenta
ilegibles: 2                     ← PDF sin texto que el OCR tampoco pudo leer
referencias sin resolver: 340    ← normas citadas que no se encontraron (o ambiguas); es esperable
tamaño de la base: 48.2 MB de 1024 MB (5 %)
```

`--reverify` vuelve a validar cada ficha verificada contra sus artículos guardados y sale con 1 si alguna ya no coincide (por ejemplo, tras cambiar el parser). Las fichas inválidas se listan con sus errores; para regenerarlas, borrar su fila en `fichas` y correr `daily`.

### Si la Gaceta cambia su HTML

`parse_listing` lanza `ListingFormatError` y `daily` termina con código 1 sin escribir nada. Para corregirlo:

1. Capturar páginas nuevas: `python ingest/scripts/capture_fixtures.py` (respeta 2 s entre pedidos).
2. Actualizar `ingest/tests/fixtures/listing_page*.html` y, si hace falta, `listing_builder.py`.
3. Ajustar `ingest/src/observatorio/gaceta/listing.py` hasta que `pytest ingest` pase.

Lo mismo para la búsqueda por número (`resolve/sources.py`, fixture `gaceta_search_789.html`).

### Ampliar los términos de neutralidad

Editar `ingest/src/observatorio/analysis/neutrality_terms.txt` (un término por línea; `#` para comentarios; se compara por palabra completa y sin distinguir mayúsculas). Después, `status --reverify` muestra qué fichas publicadas usan un término nuevo.

### Despliegue (planes gratuitos)

1. **GitHub:** el repositorio debe ser público. Secretos `DATABASE_URL`, `CLOUDFLARE_ACCOUNT_ID` y `CLOUDFLARE_API_TOKEN`; variables `ANALYSIS_MODEL`, `CONTACT_URL`, `DB_SIZE_LIMIT_MB`.
2. **Neon Free:** crear el proyecto (región cercana: `aws-sa-east-1`), habilitar `create extension vector;`, aplicar el esquema con `python -m observatorio status` y crear el rol de la web:

   ```sql
   create role web_readonly login password '<generada>';
   grant connect on database neondb to web_readonly;
   grant usage on schema public to web_readonly;
   grant select on all tables in schema public to web_readonly;
   alter default privileges in schema public grant select on tables to web_readonly;
   ```
3. **Vercel Hobby:** importar el repositorio con *Root Directory* `web/`, variables `DATABASE_URL_READONLY` (cadena pooled de Neon con `web_readonly`) y `NEXT_PUBLIC_SITE_URL`.
4. No activar opciones de pago en ninguno de los tres.

### Planes gratuitos

Límites verificados el 2026-12-03 (spec, sección 7); revisarlos antes de cada capa.

| Servicio | Límite que importa |
|---|---|
| GitHub Actions | Gratis y sin límite de minutos solo en repositorios públicos. |
| Neon Free | 1 GB por proyecto (tope duro: al llenarse fallan las escrituras), 100 horas de cómputo al mes, escala a cero. |
| Vercel Hobby | Solo uso personal y no comercial (sin anuncios ni cobros). Si se supera un límite, la función se pausa hasta 30 días. |
| Cloudflare Workers AI (Free) | 10.000 neuronas al día, se reinician a las 00:00 UTC. Medido el 2026-12-03 con dos decretos reales: una ficha con Gemma 4 26B gasta unas 85 neuronas (con `glm-4.7-flash`, unas 160), así que alcanza para decenas de decretos al día. Si la carga inicial (unas 165 fichas) no cabe en un día, se reparte sola, porque al agotarse la cuota los decretos supremos restantes quedan pendientes y la ejecución siguiente los retoma. |

**Si `status` avisa «AVISO: base al N % del límite»** (pasa el 80 %): medir qué ocupa más (`select relname, pg_size_pretty(pg_total_relation_size(oid)) from pg_class order by pg_total_relation_size(oid) desc limit 10;`). Lo primero que se puede recortar es `norm_texts.raw_text` (se puede volver a extraer del PDF) y `cited_norms.text` (se vuelve a descargar bajo demanda). Si aun así no alcanza, decidir entre pasar a un plan de pago o mover parte del archivo; no dejar que llegue al 100 %, porque Neon rechaza las escrituras.

## Decisiones

- **Texto: PDF como fuente principal** (comparado en DS 5780, 2026-12-03). El PDF es el documento oficial y trae el mismo contenido que la vista HTML `verGratis_gob`; sus saltos de línea no afectan la validación de citas porque `normalize` colapsa los espacios.
  La vista HTML conserva mejor los párrafos, pero mezcla la plantilla del sitio y habría que limpiarla aparte; queda como respaldo posible, sin implementar.
  Se quitan los pies «TEXTO DE CONSULTA», «Gaceta Oficial de Bolivia» y «Derechos Reservados © AAAA»; el OCR (Tesseract `spa`) solo corre si el PDF no tiene capa de texto.

### Fuentes para normas citadas (resolución de un salto)

- **Gaceta, búsqueda por número:** el formulario "Búsqueda por Número de Norma" de `/normas/busqueda` envía `GET /normas/busqueda?n=<número>`, que redirige a `/normas/buscar/<número>`. Devuelve tarjetas con el mismo formato que el listado, pero de todos los tipos (Ley, Decreto Supremo, Decreto Presidencial, Decreto Ley). Se filtra por tipo y número; si hay más de una coincidencia (p. ej. hay dos Leyes N° 789, de 1986 y de 2016), solo se elige una si la fecha de la referencia la distingue; si no, la referencia queda `sin_resolver`. El texto se toma del PDF (`/normas/descargarNrms/<id>`). Fixture: `ingest/tests/fixtures/gaceta_search_789.html`. Los formularios `/normas/busquedag1` (texto libre, `q`) y `/normas/busquedaAvanzada` (`data[TipoNorma][id_tipo_norma]`, `q`, `s`) no buscan por número y no se usan.
- **Lexivox (respaldo):** `https://www.lexivox.org/norms/BO-{DS|L|DL|DP}-{número}.html`. El texto está en `#normTxtId`; la fecha, en el `<title>` ("Bolivia: Ley Nº 789, 7 de febrero de 1986"). Una norma inexistente responde 200 con "Norma inexistente", sin `#normTxtId`. Fixtures: `lexivox_l789.html`, `lexivox_missing.html`.

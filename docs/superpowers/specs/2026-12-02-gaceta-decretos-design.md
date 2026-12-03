# Observatorio de Decretos de Bolivia — Diseño

Fecha: 2026-12-02. Estado: borrador para aprobación.

## 1. Intención y por qué

Mucha gente no entiende qué dicen los decretos supremos, y las redes sociales
suelen sesgar lo que "va a pasar" cuando uno entra en vigencia. Esta herramienta
trae cada decreto de la Gaceta Oficial de Bolivia, guarda el histórico y muestra,
para cada uno, un análisis de IA que separa con claridad lo que dice el texto de
lo que podría ocurrir. Es una página pública, útil para cualquier persona, y a la
vez una pieza de portafolio del autor (RAG, MCP, chat, comparación histórica).

## 2. Objetivos, no-objetivos y anti-objetivos

**Objetivos**
- Recolección diaria automática de decretos nuevos.
- Archivo histórico consultable, desde el DS 5503 (17-dic-2025) hasta hoy.
- Ficha objetiva por decreto: cada afirmación cita el artículo exacto.
- Mostrar qué cambia respecto a las normas que el decreto modifica o deroga.
- Capas posteriores: chat RAG, comparador de antecedentes, servidor MCP.
- Desactivar el "es igual a aquel decreto de hace años": mostrar, con evidencia
  del texto, en qué se parece un decreto a un antecedente y en qué difiere,
  sobre todo en finalidad declarada, mecanismos y marco legal de cada época.

**No-objetivos (v1)**
- Leyes, resoluciones y otras normas (solo decretos).
- Cuentas de usuario, comentarios, opiniones o puntajes políticos.
- Probabilidades o predicciones numéricas.
- Asesoría legal.

**Anti-objetivos (fallaría aunque funcione técnicamente)**
- Una ficha que suene objetiva pero meta un sesgo, un adjetivo valorativo o una conclusión política.
- Afirmaciones sin cita, o citas que no estén realmente en el texto.
- Confundir "lo que dice el decreto" con "lo que dicen que hará".

## 3. Lo verificado de la fuente (2026-12-02, desde el navegador del autor)

- Listado público: `https://gacetaoficialdebolivia.gob.bo/normas/listadonor/11`
  (Decretos Supremos y Presidenciales). 28.270 normas, 566 páginas, 50 por página.
- Paginación: `/normas/listadonor/11/page:N`. Orden descendente (lo más nuevo primero).
- Cada norma tiene un ID numérico creciente (405061 era la más reciente): ver en
  `/normas/verGratis_gob/{id}`, Word en `/normas/verGratis_gob1/{id}`, PDF en
  `/normas/descargarNrms/{id}`.
- Cada fila trae: edición de Gaceta (p. ej. 2136NEC), fecha de publicación,
  tipo y número, fecha del decreto y un resumen de una línea.
- `/robots.txt` responde 404: no hay restricciones publicadas.
- Mezcla Decretos Presidenciales (p. ej. designaciones de ministros interinos) con
  Decretos Supremos. Los últimos días de nov. y dic. 2026 son casi todos presidenciales.
- NO verificado: acceso desde la infraestructura donde correrá el recolector
  (posible bloqueo de IPs extranjeras). Se prueba el primer día.
- Respaldo si la Gaceta falla: Lexivox y PDFs republicados por medios y entidades.

## 4. Enfoques considerados

1. **Sitio estático con análisis precalculado.** Barato y robusto, pero sin chat ni
   comparador; luce poco como portafolio.
2. **App completa desde el día uno** (vectores, API, chat, comparador, MCP). Lo más
   vistoso, pero un fallo en la ingesta tumba todo; riesgo alto.
3. **Por capas, corpus primero.** *(Elegido por el autor.)* Ingesta y archivo con
   fichas objetivas; luego RAG + chat + comparador; al final un servidor MCP que
   expone las mismas funciones. Cada capa funciona sola. Se eligió porque la
   objetividad depende de la calidad del corpus y porque deja una historia de
   arquitectura clara.

## 5. Diseño de la capa 1 (esta versión)

### 5.1 Alcance
Todos los decretos desde el DS 5503 (~280). Carga por lotes del archivo completo
queda para más adelante, con el mismo pipeline.

### 5.2 Pipeline
1. **Descubrimiento** (diario): pedir la página 1 del listado y avanzar hasta
   encontrar un ID ya guardado. Pedidos espaciados, User-Agent identificable.
2. **Descarga**: PDF (y Word/HTML si el texto sale mejor de ahí).
3. **Extracción de texto**: texto directo del PDF; OCR solo si viene escaneado.
4. **Estructura**: partir en considerandos, títulos, capítulos, artículos,
   parágrafos e incisos, y disposiciones (adicionales, transitorias, abrogatorias).
   Extraer las referencias a otras normas (ver 5.6).
5. **Ficha de IA** (solo Decretos Supremos; los presidenciales llevan una ficha
   mínima por plantilla, sin IA).
6. **Validación automática** de la ficha (5.3).
7. **Publicación**: la página lee de la base de datos.

### 5.3 La ficha objetiva (el corazón del proyecto)
Salida estructurada con estas secciones:
- **Qué dice** (en lenguaje simple), cada punto con cita: artículo + fragmento literal.
- **Finalidad declarada y mecanismos**: el objeto y la finalidad tal como los
  expresa el propio texto (considerandos y artículo de objeto), y los
  instrumentos que usa (qué se autoriza, quién ejecuta, plazo, alcance, marco
  legal que cita). Se guarda como campos estructurados porque el comparador de
  antecedentes (6.1) compara estos campos y no solo el texto crudo.
- **Quién queda afectado** según el texto.
- **Qué cambia** respecto a la norma modificada: se calcula comparando los textos
  (diff), no se opina.
- **Cuándo rige** y **qué depende de reglamentación posterior**.
- **Escenarios posibles**, etiquetados como supuestos, con la condición explícita
  ("si se aplica X, entonces..."). Sin probabilidades ni valoraciones.
- **Límites**: qué no se puede saber a partir del texto.

Reglas de neutralidad: sin adjetivos valorativos, sin atribuir intención al
gobierno, sin comparar con opiniones de actores políticos. Lenguaje llano.

Validación automática antes de publicar: toda cita debe corresponder a un artículo
que exista y su fragmento debe aparecer literalmente en el texto; si falla, la
ficha no se publica y se reintenta o se marca "pendiente de revisión".
Cada ficha guarda modelo, versión del prompt y fecha.

### 5.4 Página pública
- Inicio: últimos decretos con resumen.
- Página del decreto: texto original y ficha lado a lado, enlaces a la fuente
  oficial, relaciones con otros decretos.
- Archivo con búsqueda por número, fecha y palabras.
- Aviso permanente: sitio no oficial, no es asesoría legal, el texto oficial manda.

### 5.5 Modelo de datos (resumen)
`normas` (id Gaceta, tipo, número, fechas, edición, URL), `textos` (versión
cruda y limpia), `articulos`, `referencias` (norma origen y ubicación, norma destino y ubicación
hasta artículo/parágrafo/inciso, tipo de relación, estado: resuelta / sin
resolver), `fichas`
(JSON, modelo, versión de prompt, estado de validación).

### 5.6 Normas referenciadas y contexto (grafo de referencias)

Casi todo decreto remite a otras normas: decretos que modifica, deroga o
reglamenta, y leyes que lo fundamentan, a menudo con la ubicación exacta
("Artículo 18 del DS 789", "Parágrafo II del Artículo 5 de la Ley 2042").

- **Extracción (en la ingesta):** detectar cada referencia y guardarla con su
  granularidad: norma → capítulo/sección → artículo → parágrafo/inciso, más el
  tipo de relación (modifica, deroga, reglamenta, se fundamenta en, cita).
  Primero con reglas (regex) y luego con verificación por IA; una referencia que
  no pueda resolverse se guarda como "sin resolver", no se inventa.
- **Resolución y contexto:** para cada referencia se busca la norma citada, en
  este orden: nuestro archivo, la búsqueda de la Gaceta por número y, como
  respaldo, Lexivox. Se descarga y se guarda el texto de esa norma, de modo que
  en la página se pueda leer el artículo citado en el mismo lugar.
- **Profundidad:** en la ingesta se resuelve un salto (lo que cita el decreto
  nuevo). Los saltos siguientes se resuelven bajo demanda (ver 6) y se guardan,
  con un límite de profundidad para no recorrer todo el ordenamiento.
- **En la página:** cada decreto muestra "Normas que cita" y "Normas que lo
  citan", cada una con el artículo concreto, y el usuario puede abrir el texto
  citado y ver el contexto que lo rodea.
- **Dos tipos de relación, mostrados distinto:** "cita explícitamente" (grafo,
  verificable) y "tema similar" (cercanía semántica, capa 2). La cercanía por
  vectores es una pista para explorar y nunca se presenta como relación legal.

## 6. Capas siguientes (diseñadas, no construidas)

**Cuándo se calcula qué (decisión de arquitectura)**
- *En la ingesta (siempre):* texto, estructura, referencias, resolución de un
  salto, embeddings por artículo (modelo abierto en el runner) y ficha. Es lo que debe ser reproducible y
  validado; si se hiciera en vivo, cada consulta sería lenta, cara y podría dar
  resultados distintos.
- *Por lotes (periódico):* clustering de los embeddings (p. ej. HDBSCAN) para
  agrupar decretos por tema; las etiquetas de cada grupo las propone la IA y se
  marcan como automáticas.
- *Bajo demanda (en la consulta, con caché):* si el chat necesita una norma
  citada que aún no está en el archivo, o seguir referencias más allá del primer
  salto, la busca en la fuente, la ingiere con el mismo pipeline, la vectoriza y
  la guarda; la siguiente persona ya la encuentra. Así el corpus crece según lo
  que la gente realmente pregunta, sin recorrer 28.000 normas por adelantado.

**Capas**
- **Capa 2**: chat RAG con respuestas citadas que combina búsqueda vectorial con
  recorrido del grafo de referencias; "temas similares" por clustering; y
  comparador histórico (decreto vs. el que modifica y vs. casos similares
  anteriores).
- **Capa 3**: servidor MCP con herramientas `buscar_decretos`, `obtener_decreto`,
  `comparar`, `relaciones`; la web y el chat consumen las mismas funciones.

### 6.1 Comparador de antecedentes

Problema: dos decretos de épocas distintas pueden parecerse mucho en el texto y
tener finalidades y mecanismos distintos (o al revés), y la gente concluye "va a
pasar lo mismo" solo por el parecido. El comparador existe para que esa
conclusión se base en evidencia y no en la apariencia.

- **Una sola función, tres superficies:** un panel "Antecedentes similares" en
  cada decreto (precalculado y con caché), el chat (que lo invoca cuando alguien
  pregunta "¿se parece a...?") y la herramienta `comparar` del MCP.
- **Cómo funciona:** (1) la búsqueda vectorial y el clustering proponen
  candidatos por tema; (2) se comparan los campos estructurados de la ficha, no
  solo la cercanía del texto; (3) se muestra una tabla lado a lado.
- **Qué muestra:** qué comparten (con citas de ambos textos); en qué difieren
  (finalidad declarada, mecanismos, alcance, plazo, quién ejecuta); el marco legal
  de cada época (qué Constitución y qué leyes citaba cada uno, tomado de sus
  propias referencias); y qué no se puede concluir del texto.
- **Qué no hace:** no predice si "pasará lo mismo", no atribuye intenciones, no
  juzga cuál fue mejor ni quién tiene razón. Funciona igual en ambos sentidos:
  si dos decretos sí comparten finalidad y mecanismos, lo dice.
- **Dependencia de datos:** para encontrar antecedentes de hace décadas hace
  falta el archivo histórico completo. Decisión propuesta para la capa 2: cargar
  texto y vectores de todo el archivo (28.270 normas; los vectores son baratos),
  con OCR donde el PDF sea escaneado, sin generar fichas de IA para todas. La
  ficha de un antecedente se genera la primera vez que se compara y se guarda.
  Para que el archivo completo quepa en el plan gratuito de Neon (1 GB por
  proyecto, ver 7), los embeddings son de 384 dimensiones y se guardan como
  `halfvec`, y se calculan en el runner con un modelo abierto, no con una API de
  pago. Antes de la carga completa se mide el tamaño real con una muestra; si no
  cabe, se decide entre partir el archivo en varios proyectos o pasar a un plan
  de pago.
- **Fuera de alcance (por ahora):** "qué pasó después" con cada antecedente. Eso
  exige fuentes externas (prensa, informes) y abre la puerta a sesgo; si se
  añade, irá con fuentes citadas y etiquetado aparte.

## 7. Decisiones del constructor (se pueden cambiar)

**Regla de costo:** todo corre en planes gratuitos, también la IA (Cloudflare
Workers AI, 10.000 neuronas al día; cambio del 2026-12-03). Límites verificados el
2026-12-03; los planes gratuitos cambian, así que se revisan antes de cada capa.

| Pieza | Servicio (plan gratuito) | Límite que importa |
|---|---|---|
| Ingesta diaria, embeddings y clustering (Python, OCR, HDBSCAN) | GitHub Actions, **repositorio público** | Runners estándar gratis y sin límite de minutos solo en repos públicos; un repo privado consume minutos medidos. |
| Postgres + pgvector | Neon Free | 1 GB por proyecto (tope duro: al llenarse fallan las escrituras), 100 horas de cómputo al mes por proyecto, escala a cero. |
| Web, chat RAG y servidor MCP | Next.js en Vercel Hobby (el chat y el MCP, como funciones de la misma app) | Solo uso personal y no comercial: sin anuncios ni cobros. Si se supera un límite, esa función se pausa hasta 30 días. |
| Fichas y verificación de referencias | Cloudflare Workers AI (plan Free), modelo `@cf/google/gemma-4-26b-a4b-it` | 10.000 neuronas al día; una ficha gasta unas 85 (medido el 2026-12-03 con dos decretos reales). Al agotarse, los decretos supremos restantes esperan a la ejecución siguiente. Algunos modelos grandes exigen el plan de pago. |
| Embeddings | Modelo abierto en el runner (384 dimensiones) | Sin costo de API; se guardan como `halfvec` para ahorrar espacio. |

- Python para la ingesta; Next.js para la web.
- Un modelo abierto de Workers AI para las fichas, con salida JSON por esquema
  (modo JSON). Es más débil que un modelo de pago: la validación contra el texto
  sigue siendo el filtro, y una ficha que no pasa queda pendiente, no se publica.
- Presidenciales sin IA (son designaciones, sin valor analítico).
- Pedidos a la Gaceta: espaciados y con User-Agent identificable.
- **Respaldo si la Gaceta bloquea a GitHub Actions:** un runner propio en una VM
  de Oracle Cloud Always Free (Arm, 2 OCPU y 12 GB desde ago-2026) en una región
  de Sudamérica. No está verificado que la Gaceta acepte esas IPs; se prueba
  igual que con Actions antes de adoptarlo.
- Alternativa evaluada y descartada por ahora: Cloudflare Workers para la web
  (10 ms de CPU por petición en el plan gratuito, poco para renderizar React) y
  D1 como base (SQLite, sin pgvector ni búsqueda en español).

## 8. Riesgos
- Bloqueo geográfico o cambios en el HTML de la Gaceta → respaldo Lexivox y alerta.
- PDFs escaneados → OCR con revisión de calidad.
- Alucinaciones del modelo → validación de citas y estado "pendiente".
- Percepción de sesgo → reglas de neutralidad, prompts públicos y reproducibles.
- Costo de IA → solo una ficha por decreto, con caché.
- Límites de los planes gratuitos → `status` informa el tamaño de la base frente
  al tope de 1 GB de Neon y avisa al pasar el 80 %; el repo se mantiene público y
  el sitio no comercial. Si un proveedor recorta su plan gratuito (Oracle lo
  redujo a la mitad en 2026), se revisa la tabla de la sección 7.
- Comparador que insinúe "pasará lo mismo" o "no pasará lo mismo" → prohibido por
  diseño; solo describe similitudes y diferencias del texto y del marco legal.
- Referencias mal detectadas o mal resueltas → verificación por IA, estado "sin
  resolver" explícito y comprobación de que el artículo citado existe.
- Cercanía vectorial leída como relación legal → separación visual y de lenguaje
  entre "cita explícitamente" y "tema similar".
- Cobertura de la fuente de normas citadas (leyes, decretos antiguos) →
  verificar qué listados existen en la Gaceta y qué cubre Lexivox.

## 9. Criterios de éxito (v1)
- Un decreto nuevo aparece en la web en menos de 24 h sin intervención.
- El 100 % de las citas de las fichas publicadas coincide con el texto.
- Las ~280 normas desde el DS 5503 están cargadas y navegables.
- Cada referencia a otra norma que el sistema resuelve lleva al artículo citado,
  y las no resueltas figuran como tales.
- Una persona sin formación legal entiende qué dice un decreto en menos de un minuto.

## 10. Pendiente para el constructor
Formato exacto del HTML de `verGratis_gob`, calidad del texto del PDF vs. Word,
nombre del proyecto y dominio (el hosting quedó decidido en la sección 7). Además: cómo busca la Gaceta
por número de norma (hay formularios de búsqueda), dónde lista las leyes (solo se
verificó el listado de decretos) y qué cobertura real tiene Lexivox para normas
recientes.

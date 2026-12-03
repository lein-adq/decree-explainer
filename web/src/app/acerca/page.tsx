import type { Metadata } from "next";

export const metadata: Metadata = { title: "Acerca de" };

export default function AboutPage() {
  return (
    <article className="page" style={{ maxWidth: 760 }}>
      <h1 style={{ margin: "0 0 24px", fontSize: 36 }}>Acerca de este sitio</h1>

      <h2 style={{ fontSize: 21, margin: "24px 0 8px" }}>De dónde salen los textos</h2>
      <p>
        Cada día revisamos el listado de decretos de la Gaceta Oficial de Bolivia y descargamos el PDF de los nuevos.
        Extraemos el texto directamente del PDF y, si el documento viene escaneado, lo leemos con reconocimiento óptico.
        Luego lo dividimos en considerandos, artículos y disposiciones, y detectamos las normas que el decreto menciona.
        El texto que rige siempre es el publicado por la Gaceta; aquí se enlaza en cada decreto.
      </p>

      <h2 style={{ fontSize: 21, margin: "24px 0 8px" }}>Qué hace la IA</h2>
      <p>
        Para cada Decreto Supremo, una IA redacta una ficha en lenguaje simple: qué dice, la finalidad declarada y los
        mecanismos que usa, a quién alcanza, cuándo rige, qué queda para reglamentos posteriores, supuestos condicionales
        («si ocurre esto, entonces el texto dispone aquello») y lo que el texto no permite saber. Lo que cambia respecto
        a una norma modificada no lo escribe la IA: se obtiene comparando los dos textos. Los decretos presidenciales no
        llevan análisis de IA.
      </p>

      <h2 style={{ fontSize: 21, margin: "24px 0 8px" }}>Cómo se verifican las citas</h2>
      <p>
        Cada afirmación de la ficha cita un artículo y un fragmento literal. Antes de publicarla, un programa comprueba que
        el artículo exista y que el fragmento aparezca tal cual en el texto del decreto, y revisa que no haya valoraciones
        ni probabilidades. Si algo no coincide, se pide una corrección; si tampoco pasa, la ficha no se muestra y el
        decreto aparece como «pendiente de verificación». Cada ficha guarda el modelo, la versión de las instrucciones y la
        fecha en que se generó.
      </p>

      <h2 style={{ fontSize: 21, margin: "24px 0 8px" }}>Qué no hace este sitio</h2>
      <p>
        No opina, no atribuye intenciones al gobierno ni a nadie, no predice qué va a pasar y no compara con opiniones de
        actores políticos. No es un sitio oficial ni ofrece asesoría legal. Una referencia que no se pudo encontrar se
        muestra como «sin resolver»; no se inventa.
      </p>
    </article>
  );
}

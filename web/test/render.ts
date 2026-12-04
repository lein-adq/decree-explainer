import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

/** Render a (possibly async) server component to an HTML string and a parsed document. */
export async function renderServer(el: ReactElement | Promise<ReactElement>): Promise<{ html: string; doc: Document }> {
  const html = renderToStaticMarkup(await el);
  const doc = new DOMParser().parseFromString(`<!doctype html><body>${html}</body>`, "text/html");
  return { html, doc };
}

export const text = (doc: Document) => (doc.body.textContent ?? "").replace(/\s+/g, " ");

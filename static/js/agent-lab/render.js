export function node(tag, text) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  return el;
}

export function rows(tag, lines) {
  const list = node(tag);
  for (const text of lines) list.append(node("li", text));
  return list;
}

export function table(headers, values) {
  const el = node("table");
  const head = el.createTHead().insertRow();
  for (const label of headers) head.append(node("th", label));
  const body = el.createTBody();
  for (const row of values) {
    const tr = body.insertRow();
    for (const text of row) tr.insertCell().textContent = text;
  }
  return el;
}

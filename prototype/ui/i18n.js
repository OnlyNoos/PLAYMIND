"use strict";

const localeSettings = window.PLAYMIND_LOCALE || { language: "es", preference: "auto" };
const appLanguage = localeSettings.language;
const localeNumber = new Intl.NumberFormat(appLanguage, { maximumFractionDigits: 1 });
const copy = window.PLAYMIND_COPY || {};

function t(message, ...values) {
  const text = copy[message] ?? message;
  return values.length ? text.replace(/\{(\d+)\}/g, (_, i) => String(values[i])) : text;
}

document.documentElement.lang = appLanguage;
if (appLanguage === "en") {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const label = node.nodeValue.trim();
    if (label && Object.hasOwn(copy, label)) node.nodeValue = node.nodeValue.replace(label, () => t(label));
  }
  for (const element of document.querySelectorAll("[aria-label], [placeholder], [title]")) {
    for (const attr of ["aria-label", "placeholder", "title"]) {
      if (element.hasAttribute(attr)) element.setAttribute(attr, t(element.getAttribute(attr)));
    }
  }
}

// Follows the Home Assistant theme: inside the sidebar the add-on runs in a
// frame of the same origin, so the theme's CSS variables can be read from the
// parent page. Stand-alone (direct access) the browser's light/dark setting counts.
import { Dark, setCssVar } from "quasar";

// our variable <- Home Assistant variable
const VARIABLES = {
  "--sc-primary": "--primary-color",
  "--sc-bg": "--primary-background-color",
  "--sc-card": "--card-background-color",
  "--sc-text": "--primary-text-color",
  "--sc-text2": "--secondary-text-color",
  "--sc-divider": "--divider-color",
  "--sc-error": "--error-color",
  "--sc-warning": "--warning-color",
  "--sc-success": "--success-color",
};

function parentRoot() {
  try {
    return window.parent !== window ? window.parent.document.documentElement : null;
  } catch {
    return null; // other origin
  }
}

/** Perceived brightness (0..1) of a CSS colour, null if it cannot be parsed. */
function brightness(color) {
  const probe = document.createElement("span");
  probe.style.color = color;
  document.body.appendChild(probe);
  const rgb = getComputedStyle(probe).color.match(/[\d.]+/g);
  probe.remove();
  return rgb ? (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255 : null;
}

function apply() {
  const root = parentRoot();
  const own = document.documentElement.style;
  const theme = root ? getComputedStyle(root) : null;
  let background = "";
  for (const [target, source] of Object.entries(VARIABLES)) {
    const value = theme ? theme.getPropertyValue(source).trim() : "";
    if (value) own.setProperty(target, value);
    else own.removeProperty(target);
    if (source === "--primary-background-color") background = value;
  }
  const level = background ? brightness(background) : null;
  Dark.set(level === null ? window.matchMedia("(prefers-color-scheme: dark)").matches : level < 0.5);
  setCssVar("primary", getComputedStyle(document.documentElement).getPropertyValue("--sc-primary").trim() || "#03a9f4");
}

export function followTheme() {
  apply();
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", apply);
  const root = parentRoot();
  // Home Assistant writes a changed theme into the style attribute of <html>.
  if (root) new MutationObserver(apply).observe(root, { attributes: true, attributeFilter: ["style"] });
}

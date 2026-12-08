/** Avoid treating clicks on links, buttons and form controls as row activation. */
export function isControlTarget(event) {
  const target = event && event.target;
  return typeof Element !== 'undefined' && target instanceof Element
    && Boolean(target.closest('a, button, input, select, textarea'));
}

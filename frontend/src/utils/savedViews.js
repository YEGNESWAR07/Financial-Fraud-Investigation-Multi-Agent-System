/** Local-only saved filters for the case inventory. */

const STORAGE_KEY = 'fraud-console-case-views';

function validFilter(value, options) {
  return options.includes(value) ? value : 'ALL';
}

export function loadSavedViews() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item === 'object' && typeof item.name === 'string')
      .map((item) => ({
        id: typeof item.id === 'string' ? item.id : `${Date.now()}-${item.name}`,
        name: item.name.slice(0, 60),
        search: typeof item.search === 'string' ? item.search.slice(0, 120) : '',
        status: validFilter(item.status, ['ALL', 'PENDING', 'RUNNING', 'AWAITING_REVIEW', 'COMPLETED', 'ERROR', 'MANUAL_REVIEW']),
        priority: validFilter(item.priority, ['ALL', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
      }));
  } catch (error) {
    return [];
  }
}

export function persistSavedViews(views) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(views));
    return true;
  } catch (error) {
    return false;
  }
}

// Only the isolated script constructs a Market snapshot. Never forward arbitrary
// page messages, storage entries, saved setup names or extension preferences.
function marketFilters(config) {
  const filters = {};
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i);
    if (!/^rcf_(?:native_btn_filter-button-[\w-]{1,80}|native_txt_filter-[\w-]{1,64}|premium_(?:min|max)|custom_(?:copies|hoarded|sellers|owners)_(?:min|max)|drop_enabled)$/.test(key)) continue;
    const value = localStorage.getItem(key);
    if (/^(true|false|[-+.\d,]{0,32})$/.test(value)) filters[key] = value;
  }
  const deleted = JSON.parse(localStorage.getItem('rcf_deleted_items') || '[]');
  if (Array.isArray(deleted)) filters.rcf_deleted_items = JSON.stringify(deleted.filter(validId).slice(0, 50000).map(Number));
  if (filters.rcf_drop_enabled === 'true' && config) {
    filters.rcf_drop_cfg = JSON.stringify({
      max_value_threshold:config.max, whitelist:[...config.exceptions],
      price_ranges:config.bands.map(({low, high, tol}) => ({low, high, tol}))
    });
  }
  return filters;
}

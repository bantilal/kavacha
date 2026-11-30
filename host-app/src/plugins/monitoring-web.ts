// Web fallback: browser dev has no battery/usage-stats APIs. Return safe empty data.
const diagnostics = async () => ({ battery_pct: null, network_type: navigator.onLine ? 'online' : 'offline', device_model: '', os_version: '' });
const approvedUsage = async () => ({ granted: false, usage: {} });
const openUsageAccessSettings = async () => { throw new Error('Usage access is only available in the Android app.'); };

export default { diagnostics, approvedUsage, openUsageAccessSettings };

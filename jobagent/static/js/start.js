/* Loaded last: opens the page in the address and starts the background checks. */
if (state.token || location.hash) fromAddress();
render();
poll();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

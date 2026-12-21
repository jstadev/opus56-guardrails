// Runs before first paint, so the page never flashes the wrong theme.
try {
  const saved = localStorage.getItem('theme');
  if (saved === 'dark' || saved === 'light') document.documentElement.dataset.theme = saved;
} catch { /* storage is off: the light theme stays */ }

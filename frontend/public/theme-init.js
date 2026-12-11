try {
  const theme = localStorage.getItem("sitewatch-theme");
  const dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
} catch {
  // Keep the light theme if the browser blocks local storage.
}

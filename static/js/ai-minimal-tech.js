// A manual reading preference overrides the picture's system media query.
document.addEventListener("reader:color", event => {
  const night = document.querySelector(".mt-cover source");
  if (night) night.media = event.detail.dark ? "all" : "not all";
});

document.getElementById("btn-add-post").addEventListener("click", () => {
  const input = document.getElementById("new-post-input");
  const text = input.value.trim();
  if (!text) return;

  const card = document.createElement("div");
  card.className = "post-card";

  const author = document.createElement("div");
  author.className = "post-author";
  author.textContent = "@voce · Teste ao vivo";

  const body = document.createElement("div");
  body.className = "post-body";
  body.setAttribute("data-filtrosoberano-post", "1");
  body.textContent = text;

  card.appendChild(author);
  card.appendChild(body);

  const feed = document.getElementById("feed-list");
  feed.insertBefore(card, feed.firstChild);
  input.value = "";
});

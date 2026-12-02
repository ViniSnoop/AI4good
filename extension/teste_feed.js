function wrapCanvasLines(ctx, text, maxWidth) {
  const words = text.split(" ");
  const lines = [];
  let line = "";
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = w;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function renderWhatsappDemoImage() {
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 250;
  const ctx = canvas.getContext("2d");

  ctx.fillStyle = "#ece5dd";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  // Balão WhatsApp
  ctx.fillStyle = "#dcf8c6";
  ctx.strokeStyle = "#cbd5c0";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(28, 26, 584, 196, 14);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = "#6b7280";
  ctx.font = "italic 15px system-ui, sans-serif";
  ctx.fillText("Encaminhada com frequência", 48, 54);

  ctx.fillStyle = "#18181b";
  ctx.font = "600 22px system-ui, sans-serif";
  const text =
    "ATENÇÃO URGENTE! Repassem antes que apaguem: vão confiscar todas as poupanças amanhã de madrugada! Espalhem nos grupos!!";
  const lines = wrapCanvasLines(ctx, text, 540);
  let y = 92;
  for (const ln of lines) {
    ctx.fillText(ln, 48, y);
    y += 30;
  }

  ctx.fillStyle = "#6b7280";
  ctx.font = "14px system-ui, sans-serif";
  ctx.fillText("19:42", 554, 206);
  return canvas.toDataURL("image/png");
}

function renderInstagramDemoImage() {
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 340;
  const ctx = canvas.getContext("2d");

  const grad = ctx.createLinearGradient(0, 0, 640, 340);
  grad.addColorStop(0, "#1e3a8a");
  grad.addColorStop(1, "#7c3aed");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  ctx.fillStyle = "#ffffff";
  ctx.font = "700 26px system-ui, sans-serif";
  ctx.textAlign = "center";
  const text =
    "Esse deputado é um mentiroso safado e vagabundo que só serve para enganar o povo brasileiro!";
  const lines = wrapCanvasLines(ctx, text, 540);
  const startY = 170 - ((lines.length - 1) * 38) / 2;
  lines.forEach((ln, idx) => {
    ctx.fillStyle = "rgba(0,0,0,0.35)";
    ctx.fillText(ln, 322, startY + idx * 38 + 2);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(ln, 320, startY + idx * 38);
  });
  return canvas.toDataURL("image/png");
}

function renderLandscapeNoTextImage() {
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 240;
  const ctx = canvas.getContext("2d");

  const sky = ctx.createLinearGradient(0, 0, 0, 240);
  sky.addColorStop(0, "#38bdf8");
  sky.addColorStop(1, "#fef08a");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 640, 240);

  ctx.fillStyle = "#facc15";
  ctx.beginPath();
  ctx.arc(520, 65, 36, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = "#166534";
  ctx.beginPath();
  ctx.moveTo(0, 240);
  ctx.lineTo(180, 110);
  ctx.lineTo(390, 240);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = "#15803d";
  ctx.beginPath();
  ctx.moveTo(220, 240);
  ctx.lineTo(440, 95);
  ctx.lineTo(640, 240);
  ctx.closePath();
  ctx.fill();

  return canvas.toDataURL("image/png");
}

const imgWa = document.getElementById("ocr-demo-whatsapp");
if (imgWa) imgWa.src = renderWhatsappDemoImage();
const imgIg = document.getElementById("ocr-demo-instagram");
if (imgIg) imgIg.src = renderInstagramDemoImage();
const imgNoText = document.getElementById("ocr-demo-notext");
if (imgNoText) imgNoText.src = renderLandscapeNoTextImage();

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

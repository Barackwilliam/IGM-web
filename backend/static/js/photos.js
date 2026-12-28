// Picha zinapunguzwa kwenye simu kabla ya kutumwa, ili mtu asitumie data nyingi.
(() => {
  const MAX_SIDE = 1600;
  document.querySelectorAll("[data-photos]").forEach(setUp);

  function setUp(box) {
    const input = box.querySelector("input[type=file]");
    const form = input.form;
    const max = Number(box.dataset.max);
    let photos = [];

    async function shrink(file) {
      try {
        const image = await createImageBitmap(file);
        const scale = Math.min(1, MAX_SIDE / Math.max(image.width, image.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(image.width * scale);
        canvas.height = Math.round(image.height * scale);
        const context = canvas.getContext("2d");
        context.fillStyle = "#fff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise((done) => canvas.toBlob(done, "image/jpeg", 0.85));
        return blob && blob.size < file.size ? new File([blob], "photo.jpg", { type: blob.type }) : file;
      } catch {
        return file; // server itaeleza tatizo la picha
      }
    }

    function setInput() {
      const transfer = new DataTransfer();
      photos.forEach((photo) => transfer.items.add(photo));
      input.files = transfer.files;
    }

    function preview(photo) {
      const item = document.createElement("div");
      item.className = "photo-preview";
      const image = document.createElement("img");
      image.src = URL.createObjectURL(photo);
      image.alt = "";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "×";
      remove.setAttribute("aria-label", box.dataset.remove);
      remove.addEventListener("click", () => {
        photos = photos.filter((other) => other !== photo);
        URL.revokeObjectURL(image.src);
        item.remove();
        update();
      });
      item.append(image, remove);
      return item;
    }

    function update() {
      setInput();
      input.closest("label").hidden = photos.length >= max;
    }

    input.addEventListener("change", async () => {
      const chosen = [...input.files];
      const buttons = form.querySelectorAll("button");
      buttons.forEach((button) => (button.disabled = true));
      const small = [];
      for (const file of chosen) small.push(await shrink(file)); // moja moja, simu ina memory ndogo
      buttons.forEach((button) => (button.disabled = false));

      if ("sendWhenChosen" in form.dataset) {
        photos = small;
        setInput();
        if (small.length) form.submit();
        return;
      }
      const added = small.slice(0, max - photos.length);
      photos.push(...added);
      input.closest("label").before(...added.map(preview));
      update();
    });
  }
})();

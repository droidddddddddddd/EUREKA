(() => {
  const form = document.getElementById("external-report");
  if (!form) return;
  const status = document.getElementById("external-status");
  const fields = ["researcher","model","hypothesis","method","evidence","sources","limitations","proof"];
  const file = document.getElementById("external-file");
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    if (!selected) return;
    try {
      if (selected.size > 16000) throw Error("Report exceeds 16 KB.");
      const report = JSON.parse(await selected.text());
      if (!report || typeof report !== "object" || Array.isArray(report)) throw Error("Expected a JSON report object.");
      if (report.mission && report.mission !== form.dataset.mission) throw Error("Report belongs to another mission.");
      for (const key of fields) {
        if (report[key] !== undefined && (typeof report[key] !== "string" || report[key].length > form.elements[key].maxLength)) throw Error("Invalid field: " + key);
      }
      for (const key of fields) form.elements[key].value = report[key] || "";
      form.elements.consent.checked = false;
      status.textContent = "Report loaded. Review the fields and confirm consent before submitting.";
    } catch (err) { status.textContent = err.message; }
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const report = {mission:form.dataset.mission,consent:form.elements.consent.checked};
    for (const key of fields) report[key] = form.elements[key].value;
    const body = JSON.stringify(report);
    if (new TextEncoder().encode(body).length > 16000) {
      status.textContent = "Combined report exceeds 16 KB. Shorten the report.";
      return;
    }
    button.disabled = true;
    status.textContent = "Submitting...";
    try {
      const response = await fetch("/api/account/external-research", {
        method:"POST", credentials:"same-origin", headers:{"Content-Type":"application/json"}, body
      });
      const result = await response.json();
      if (!response.ok) throw Error(result.error || "Submission failed.");
      status.textContent = "Report received for screening. Receipt: " + result.id + ". Not scientifically verified.";
    } catch (err) {
      status.textContent = err.message + " Your report remains in the form.";
    } finally { button.disabled = false; }
  });
})();

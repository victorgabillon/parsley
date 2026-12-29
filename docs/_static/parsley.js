/* Optional presentation only: all configuration outcomes come from Python. */
document.addEventListener("DOMContentLoaded", () => {
  const demo = document.querySelector(".precedence-demo");
  if (demo) {
    const states = JSON.parse(document.getElementById("demo-states").textContent);
    const yaml = document.getElementById("demo-yaml");
    const cli = document.getElementById("demo-cli");
    const color = document.getElementById("demo-color");
    const extra = document.getElementById("demo-extra");
    const render = () => {
      const key = [Number(yaml.checked), cli.value, Number(color.checked), extra.value].join("|");
      const state = states[key];
      demo.querySelectorAll("tbody tr").forEach((row, i) => {
        row.querySelector(".winning-value").textContent = state.rows[i].value;
        row.querySelector(".source-label").textContent = state.rows[i].source;
        row.querySelector(".overwritten").textContent = state.rows[i].overwritten;
      });
      document.getElementById("demo-invocation").textContent = state.invocation;
      document.getElementById("demo-summary").textContent = state.summary;
      document.getElementById("demo-object").textContent = state.configuration;
      document.getElementById("demo-status").textContent = state.rows.map(
        row => `${row.path}: ${row.value}, from ${row.source}.`
      ).join(" ");
    };
    [yaml, cli, color, extra].forEach(input => input.addEventListener("change", render));
    demo.querySelector(".demo-controls").hidden = false;
  }
  if (!navigator.clipboard) return;
  document.querySelectorAll("div.highlight > pre, pre.demo-code").forEach(pre => {
    if (pre.closest(".highlight-text, .highlight-output, .source-signature")) return;
    if (pre.querySelector("#demo-object")) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "copy-code";
    button.textContent = "Copy";
    button.setAttribute("aria-label", "Copy code to clipboard");
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(pre.textContent);
        button.textContent = "Copied";
        setTimeout(() => { button.textContent = "Copy"; }, 1500);
      } catch { button.textContent = "Select to copy"; }
    });
    pre.before(button);
  });
});

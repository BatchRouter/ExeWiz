import { app, BrowserWindow } from "electron";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

app.whenReady().then(async () => {
  const window = new BrowserWindow({
    width: 1120, height: 760,
    minWidth: 820, minHeight: 640,
    autoHideMenuBar: true,
    backgroundColor: "#0c1121",
    webPreferences: { sandbox: true, contextIsolation: true },
  });
  const resource = new URL("../assets/limit.txt", import.meta.url);
  const limit = await readFile(resource, "utf8").catch(() => "");
  await window.loadFile(fileURLToPath(new URL("../index.html", import.meta.url)), { query: { limit } });
});
app.on("window-all-closed", () => app.quit());

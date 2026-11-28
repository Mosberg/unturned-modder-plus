/**
 * Unturned Modder for VS Code.
 *
 * A thin front end for the `um` CLI: every command runs the same launcher a human or an agent would
 * (`uv run --project <root> python -m um ...`, or `python -m um` without uv). Arguments go through
 * ProcessExecution as an argv array, so prompts and paths with quotes or spaces never pass through a shell.
 */
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";

const SECTION = "unturnedModder";

/** The unturned-modder clone: the setting, else the first workspace folder holding providers/registry.json. */
function repoRoot(): string | undefined {
  const configured = vscode.workspace.getConfiguration(SECTION).get<string>("root");
  if (configured) {
    return configured;
  }
  for (const folder of vscode.workspace.workspaceFolders ?? []) {
    if (fs.existsSync(path.join(folder.uri.fsPath, "providers", "registry.json"))) {
      return folder.uri.fsPath;
    }
  }
  return undefined;
}

function hasOnPath(exe: string): boolean {
  const dirs = (process.env.PATH ?? "").split(path.delimiter);
  const names = process.platform === "win32" ? [`${exe}.exe`, `${exe}.cmd`] : [exe];
  return dirs.some((d) => names.some((n) => fs.existsSync(path.join(d, n))));
}

/** Run `um <args>` as a VS Code task in the integrated terminal. */
async function um(label: string, args: string[]): Promise<void> {
  const root = repoRoot();
  if (!root) {
    void vscode.window.showErrorMessage(
      "Unturned Modder: open the unturned-modder folder, or set unturnedModder.root.");
    return;
  }
  const exec = hasOnPath("uv")
    ? new vscode.ProcessExecution("uv", ["run", "--quiet", "--project", root, "python", "-m", "um", ...args], { cwd: root })
    : new vscode.ProcessExecution(process.platform === "win32" ? "python" : "python3", ["-m", "um", ...args],
        { cwd: root, env: { PYTHONPATH: root } });
  const task = new vscode.Task({ type: "process", um: label }, vscode.TaskScope.Workspace, label, "unturned-modder", exec);
  task.presentationOptions = { reveal: vscode.TaskRevealKind.Always, panel: vscode.TaskPanelKind.Dedicated, clear: true };
  await vscode.tasks.executeTask(task);
}

async function ask(prompt: string, placeHolder?: string): Promise<string | undefined> {
  const value = await vscode.window.showInputBox({ prompt, placeHolder, ignoreFocusOut: true });
  return value?.trim() || undefined;
}

async function pickPath(title: string, folders: boolean): Promise<string | undefined> {
  const picked = await vscode.window.showOpenDialog({
    title, canSelectFiles: !folders, canSelectFolders: folders, canSelectMany: false,
  });
  return picked?.[0]?.fsPath;
}

/** Current editor file, or a file picked in a dialog. */
async function currentOrPickedFile(title: string): Promise<string | undefined> {
  const doc = vscode.window.activeTextEditor?.document;
  if (doc && doc.uri.scheme === "file") {
    const choice = await vscode.window.showQuickPick([`Current file: ${path.basename(doc.fileName)}`, "Pick a file..."],
      { title });
    if (!choice) {
      return undefined;
    }
    if (choice.startsWith("Current")) {
      return doc.fileName;
    }
  }
  return pickPath(title, false);
}

async function openSkill(): Promise<void> {
  const root = repoRoot();
  if (!root) {
    return;
  }
  const dir = path.join(root, "skills");
  const skills = fs.readdirSync(dir).filter((s) => fs.existsSync(path.join(dir, s, "SKILL.md"))).sort();
  const pick = await vscode.window.showQuickPick(skills, { title: "Open a skill" });
  if (pick) {
    await vscode.window.showTextDocument(vscode.Uri.file(path.join(dir, pick, "SKILL.md")));
  }
}

export function activate(context: vscode.ExtensionContext): void {
  const register = (id: string, fn: () => unknown) =>
    context.subscriptions.push(vscode.commands.registerCommand(`${SECTION}.${id}`, fn));

  register("doctor", async () => {
    const sdk = vscode.workspace.getConfiguration(SECTION).get<string>("sdkDir");
    await um("u3 doctor", sdk ? ["u3", "doctor", "--sdk-dir", sdk] : ["u3", "doctor"]);
    await um("local doctor", ["local", "doctor"]);
  });
  register("validate", async () => {
    const dir = await pickPath("Mod folder to validate", true);
    if (dir) {
      await um("u3 validate", ["u3", "validate", "--dir", dir, "--vanilla"]);
    }
  });
  register("kbSearch", async () => {
    const q = await ask("Search the knowledge base", "unturned masterbundle");
    if (q) {
      await um("kb search", ["kb", "search", q]);
    }
  });
  register("openSkill", openSkill);
  register("localDigest", async () => {
    const file = await currentOrPickedFile("File to digest locally");
    if (file) {
      await um("local digest", ["local", "digest", file, "--grep", "error|exception|warn|fail"]);
    }
  });
  register("localDelegate", async () => {
    const spec = await ask("Precise spec for Cline on LM Studio (runs in a git worktree)");
    if (spec) {
      await um("local delegate", ["local", "delegate", spec, "--cwd", repoRoot() ?? ".", "--worktree"]);
    }
  });
  register("localSavings", () => um("local savings", ["local", "savings"]));
  register("providersSync", () => um("providers sync", ["providers", "sync"]));
  register("checks", async () => {
    await um("providers check", ["providers", "check"]);
    await um("kb check", ["kb", "check", "--index"]);
    await um("publish check", ["publish", "check", "."]);
  });
}

export function deactivate(): void {
  // nothing to clean up: tasks end on their own
}

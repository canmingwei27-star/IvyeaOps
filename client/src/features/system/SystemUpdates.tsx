import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { errText } from "../../lib/errText";

type UpdateState = {
  configured: boolean;
  phase: string;
  message: string;
  available?: boolean;
  autoEnabled?: boolean;
  activeRequestId?: string;
  currentVersion?: string;
  currentRevision?: string;
  lastCheckAt?: string;
  lastUpdateAt?: string;
  backupFile?: string;
  lastError?: string;
  events?: { time: string; message: string }[];
};

type Action = "check" | "install" | "configure" | "stop";

const PROGRESS: Record<string, number> = {
  downloading: 20, backing_up: 45, restarting: 65, health_check: 85, updated: 100,
};

const ACTIVE = new Set(["downloading", "backing_up", "restarting", "health_check", "rolling_back", "recovering"]);

export default function SystemUpdates() {
  const [state, setState] = useState<UpdateState>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const { data } = await api.get<UpdateState>("/system-updates", { timeout: 3000 });
        if (active) setState(data);
      } catch {
        // The website briefly goes offline while the updater replaces it.
        if (active) setState(undefined);
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 2500);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  async function run(action: Action, autoEnabled?: boolean) {
    setPending(true);
    setError("");
    try {
      await api.post("/system-updates", { action, auto_enabled: autoEnabled });
    } catch (err) {
      setError(errText(err, "提交更新操作失败"));
    } finally {
      setPending(false);
    }
  }

  const busy = !!state?.activeRequestId || ACTIVE.has(state?.phase || "");
  const disabled = !state?.configured || pending || busy;
  return (
    <div style={{ padding: 24, maxWidth: 900 }}>
      <h1>系统更新</h1>
      <p role="status">{state?.message || "正在连接更新助手…"}</p>
      {state && PROGRESS[state.phase] !== undefined && (
        <progress aria-label="更新阶段" value={PROGRESS[state.phase]} max={100} />
      )}
      {state?.configured && (
        <dl>
          <dt>当前版本</dt><dd>{state.currentRevision?.slice(0, 12) || state.currentVersion || "待检测"}</dd>
          {state.lastCheckAt && <><dt>最近检查</dt><dd>{new Date(state.lastCheckAt).toLocaleString()}</dd></>}
          {state.lastUpdateAt && <><dt>最近更新</dt><dd>{new Date(state.lastUpdateAt).toLocaleString()}</dd></>}
          {state.backupFile && <><dt>最近备份</dt><dd>{state.backupFile}</dd></>}
        </dl>
      )}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
        <button className="dsx-btn" disabled={disabled} onClick={() => void run("check")}>检查更新</button>
        <button className="dsx-btn primary" disabled={disabled || !state?.available}
          onClick={() => void run("install")}>安装更新</button>
        <button className="dsx-btn" disabled={!state?.configured || pending || state?.phase !== "downloading"}
          onClick={() => void run("stop")}>停止下载</button>
        <label>
          <input type="checkbox" checked={!!state?.autoEnabled} disabled={disabled}
            onChange={e => void run("configure", e.target.checked)} /> 自动安装更新
        </label>
      </div>
      {(error || state?.lastError) && <p role="alert">{error || state?.lastError}</p>}
      {!!state?.events?.length && (
        <ol>{[...state.events].reverse().map((event, i) => (
          <li key={event.time + i}>{new Date(event.time).toLocaleString()} {event.message}</li>
        ))}</ol>
      )}
    </div>
  );
}

import { Suspense, useEffect, useState } from "react";
import { lazyRetry } from "../../../lib/lazyRetry";
import { getSettings, patchSettings, type HubSettings } from "../../../api/settings";
import { checkConnection, getConnections, type ConnItem } from "../../../api/connections";
import { errText } from "../../../lib/errText";
import { Field, SecretInput, Tag, TxtInput } from "./fields";
import Fold from "./Fold";
import { ConnStatusBar } from "./ConnStatus";

const LingXingConfig = lazyRetry(() => import("../LingXingConfig"));
const LingxingAccounts = lazyRetry(() => import("./LingxingAccounts"));

export default function LingxingPanel({ item, onItem }: {
  item?: ConnItem; onItem?: (it: ConnItem) => void;
}) {
  const [own, setOwn] = useState<ConnItem | undefined>(item);
  const cur = item ?? own;
  const setItem = (it: ConnItem) => { setOwn(it); onItem?.(it); };

  const [cfg, setCfg] = useState<Record<string, any> | null>(null);
  const [url, setUrl] = useState("");
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const loadCfg = async () => {
    const s = (await getSettings()).settings || {};
    setCfg(s);
    setUrl(s.lingxing_mcp_url || "");
  };
  useEffect(() => {
    void loadCfg().catch((e) => setMsg({ ok: false, text: errText(e, "读取配置失败") }));
    if (!item) {
      getConnections()
        .then((r) => setOwn(r.items.find((x) => x.id === "lingxing")))
        .catch(() => undefined);
    }
  }, []);

  const hasSecret = !!cfg?.lingxing_mcp_key;

  const connect = async () => {
    if (!secret.trim() && !hasSecret) { setMsg({ ok: false, text: "先填 MCP 密钥" }); return; }
    setBusy("connect"); setMsg(null);
    try {
      const patch: Partial<HubSettings> = { lingxing_mcp_url: url.trim() };
      if (secret.trim()) patch.lingxing_mcp_key = secret.trim();
      await patchSettings(patch);
      setSecret("");
      let it = await checkConnection("lingxing", true);
      if (it.state === "ok" && !cfg?.lingxing_enabled) {
        await patchSettings({ lingxing_enabled: true });
        it = await checkConnection("lingxing", false);
        setMsg({ ok: true, text: "已连上，并打开了只读数据。写操作仍然关着。" });
      }
      setItem(it);
      await loadCfg();
    } catch (e: any) {
      setMsg({ ok: false, text: errText(e, "连接失败") });
    } finally { setBusy(""); }
  };

  const recheck = async () => {
    setBusy("check");
    try { setItem(await checkConnection("lingxing", true)); }
    catch (e: any) { setMsg({ ok: false, text: errText(e, "检查失败") }); }
    finally { setBusy(""); }
  };

  // 单独用的时候外面没有系统配置页的 .hs-page，连接卡那套样式（状态条、折叠项）是挂在
  // 它下面的 —— 自己包一层，不然状态条和「高级设置」都是裸的。
  const body = (
    <div className="cnx-form">
      {/* 嵌在连接卡里时，状态栏由卡片面板画；单独用的时候自己画一条 */}
      {!item && cur && <ConnStatusBar item={cur} busy={busy === "check"} onCheck={recheck} />}
      <strong>领星 MCP</strong>
      <div className="hs-row2">
        <Field label="MCP 地址">
          <TxtInput value={url} onChange={setUrl} placeholder="https://openmcp.lingxing.com/mcp-servers/lingxing-mcp" />
        </Field>
        <Field label={<><Tag kind="req">必填</Tag>MCP 密钥</>}>
          <SecretInput value={secret} onChange={setSecret} placeholder={hasSecret ? "已保存，留空不改" : "X-Mcp-Key"} />
        </Field>
      </div>
      <div className="hs-hint">在领星 ERP 的 MCP 设置中获取密钥。连接后可在高级设置核对工具目录和配置工具映射。</div>
      <div className="cnx-actions">
        <button className="dsx-btn sm primary" type="button" onClick={connect} disabled={!!busy}>
          {busy === "connect" ? "连接中…" : "连接"}
        </button>
        {msg && <span className={"hs-test-result " + (msg.ok ? "ok" : "err")}>{msg.text}</span>}
      </div>

      {/* 多个领星账号：另一家公司 / 另一个品牌的领星。只有主账号配好之后才有意义 */}
      {hasSecret && (
        <Fold id="lingxing-accounts" title="更多领星账号" summary="另一家公司或品牌的领星，店铺会合并到各板块"
          nav={false} sub>
          <Suspense fallback={<div className="skeleton line lg" />}>
            <LingxingAccounts />
          </Suspense>
        </Fold>
      )}

      {/* 单独用（我的店铺齿轮弹窗）时默认展开：去那里的人多半就是来调执行档位、预热这些的 */}
      <Fold id="lingxing-advanced" title="高级设置" summary="数据开关 · 执行档位 · 预热 · 优化参数 · 复核模型"
        nav={false} sub defaultOpen={!item}>
        <Suspense fallback={<div className="skeleton line lg" />}>
          <LingXingConfig embedded />
        </Suspense>
      </Fold>
    </div>
  );
  return item ? body : <div className="hs-page lx-connect">{body}</div>;
}

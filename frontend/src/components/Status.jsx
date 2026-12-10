export default function Status({ ok, tone, children }) {
  let cls = "status";
  if (tone === "good" || ok === true) cls += " good";
  else if (tone === "bad" || ok === false) cls += " bad";
  else if (tone === "warn") cls += " warn";
  return <span className={cls}>{children}</span>;
}

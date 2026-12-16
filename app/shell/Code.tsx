export default function Code({code}: {code: string}) {
  return <pre className="overflow-auto rounded bg-muted p-3 text-xs"><code>{code}</code></pre>;
}

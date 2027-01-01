export default function Code({code}: {code: string; language?: string}) {
  return <pre className="overflow-auto rounded bg-muted p-3 text-xs"><code>{code}</code></pre>;
}

/** What the welcome screen knows and the composer's agent menu needs. */
export const agents: {choose: (provider: string) => void; supported: string[]; signedOut: boolean} = {
  choose: () => {}, supported: ["codex", "claude", "opencode"], signedOut: false,
};
export const agentName = (id: string) => ({codex: "Codex", claude: "Claude Code", opencode: "OpenCode"} as Record<string, string>)[id] ?? id;

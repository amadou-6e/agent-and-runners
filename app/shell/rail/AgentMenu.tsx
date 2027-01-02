import { useState, type ComponentProps } from "react";
import { Check } from "lucide-react";
import { Link } from "react-router-dom";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import ProviderIcon from "../../frontend/langflow-skill-viewer/assistant/ProviderIcon";
import type AccountSelection from "../../frontend/langflow-skill-viewer/assistant/composer/AccountSelection";
import type ModelSelection from "../../frontend/langflow-skill-viewer/assistant/composer/ModelSelection";
import { agents, agentName } from "./agents";

/** One slim menu: agent line, account, models, then effort as a pill with a dot per level. */
export default function AgentMenu({account, model}: {
  account: ComponentProps<typeof AccountSelection>; model: ComponentProps<typeof ModelSelection>;
}) {
  const [open, setOpen] = useState(false);
  const short = (id: string) => id.replace(/^opencode-go\//, "");
  const connected = account.accounts.filter(item => item.lifecycle === "connected");
  const efforts = model.models?.models.find(item => item.id === model.model)?.efforts ?? [];
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button type="button" className="rail-chip" aria-label="Choose model and effort"
          title={`${agentName(account.provider)}${model.model ? ` · ${short(model.model)} · ${model.effort}` : ""}`}>
          <ProviderIcon provider={account.provider} monochrome className="h-3.5 w-3.5" />
          <b>{short(model.model) || agentName(account.provider)}</b>
          {model.effort && <span>· {model.effort}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" side="top" sideOffset={6} className="rail-menu" aria-label="Agent, model and effort">
        <div className="rail-agents" role="group" aria-label="Agent">
          {agents.supported.map(id => (
            <button key={id} type="button" aria-pressed={id === account.provider} disabled={account.disabled && id !== account.provider}
              onClick={() => { if (id !== account.provider) agents.choose(id); }}>
              <ProviderIcon provider={id} monochrome className="h-3.5 w-3.5" />{agentName(id)}
            </button>
          ))}
        </div>
        {connected.length > 1 && connected.map(item => (
          <button key={item.connection_id} type="button" className="rail-item" disabled={account.disabled}
            aria-pressed={item.connection_id === account.selected} onClick={() => account.onSelect(item)}>
            <span>{item.label}</span>{item.connection_id === account.selected && <Check size={12} />}
          </button>
        ))}
        {!connected.length && (
          <Link className="rail-item" to="/settings/providers" onClick={() => account.onManageAccounts?.()}>
            Connect {agentName(account.provider)}
          </Link>
        )}
        <div className="rail-models" role="group" aria-label="Model">
          {model.models?.models.map(item => (
            <button key={item.id} type="button" className="rail-item" disabled={model.disabled}
              aria-pressed={item.id === model.model} onClick={() => model.onModel(item.id)}>
              <span>{short(item.id)}</span>{item.id === model.model && <Check size={12} />}
            </button>
          ))}
        </div>
        {efforts.length > 0 && (
          <div className="rail-effort">
            <div role="radiogroup" aria-label="Reasoning effort">
              {efforts.map(value => (
                <button key={value} type="button" role="radio" aria-checked={value === model.effort} aria-label={value} title={value}
                  disabled={model.disabled} onClick={() => model.onEffort(value)} />
              ))}
            </div>
            <small>{model.effort}</small>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}

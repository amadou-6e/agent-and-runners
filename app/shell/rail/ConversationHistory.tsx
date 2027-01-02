import type {
  Dispatch,
  SetStateAction,
  MutableRefObject,
  ReactNode,
} from "react";
import { ChevronLeft, ChevronRight, Loader2, Plus } from "lucide-react";
import { stateLabel, type ConversationIndex } from "../../frontend/langflow-skill-viewer/assistant/models";
import useHistoryPagination from "../../frontend/langflow-skill-viewer/assistant/history/useHistoryPagination";
import useHistoryWidth from "../../frontend/langflow-skill-viewer/assistant/history/useHistoryWidth";

function age(seconds: number) {
  const minutes = Math.max(0, Math.floor((Date.now() / 1000 - seconds) / 60));
  return minutes < 1 ? "now" : minutes < 60 ? `${minutes}m` : minutes < 1440 ? `${Math.floor(minutes / 60)}h` : `${Math.floor(minutes / 1440)}d`;
}

export default function ConversationHistory({
  index,
  onIndex,
  generation,
  owner,
  selected,
  embedded,
  history,
  historyControl,
  headerActions,
  fail,
  onSelect,
  onNew,
  onToggle,
}: {
  index: ConversationIndex;
  onIndex: Dispatch<SetStateAction<ConversationIndex>>;
  generation: MutableRefObject<number>;
  owner?: string;
  selected: string;
  embedded: boolean;
  history: boolean;
  historyControl: ReactNode;
  headerActions: ReactNode;
  fail: (error: unknown) => void;
  onSelect: (id: string) => void;
  onNew: () => void;
  onToggle: () => void;
}) {
  const { historyList, historySentinel, loadingHistory, olderConversations } =
    useHistoryPagination({
      index,
      onIndex,
      generation,
      owner,
      visible: history,
      fail,
    });
  const {
    panel,
    width,
    maximum,
    drag,
    onPointerDown,
    onPointerMove,
    onPointerUp,
    onKeyDown,
  } = useHistoryWidth(history);
  return (
    <div
      ref={panel}
      style={!embedded && history ? { width, maxWidth: "75vw" } : undefined}
      className={`relative min-h-0 shrink-0 ${history ? (embedded ? "w-full" : "") : embedded ? "hidden" : "w-5"}`}
    >
      <aside
        hidden={!history}
        className={`${history ? "flex" : "hidden"} h-full flex-col rail-history`}
        aria-label="Conversations"
      >
        <div className="rail-history-head">
          <h2 className="flex-1">Chats</h2>
          <button type="button" aria-label="New conversation" title="New chat" onClick={onNew}><Plus size={15} /></button>
          {embedded && (
            <>
              {historyControl}
              {headerActions}
            </>
          )}
        </div>
        <nav
          ref={historyList}
          aria-label="Conversation history"
          className="min-h-0 flex-1 overflow-y-auto"
          onScroll={(event) => {
            const list = event.currentTarget;
            if (list.scrollHeight - list.scrollTop - list.clientHeight < 100)
              void olderConversations();
          }}
        >
          {index.conversations.map((item) => (
            <button key={item.id} type="button" className="rail-row" aria-current={selected === item.id ? "page" : undefined}
              title={item.active_message_id ? `${item.title} · ${stateLabel(item.state)}` : item.title}
              onClick={() => onSelect(item.id)}>
              <span>{item.title}</span>
              {item.active_message_id
                ? <Loader2 size={12} className="shrink-0 animate-spin" aria-label="Conversation working" />
                : <time>{age(item.updated_at)}</time>}
            </button>
          ))}
          <div ref={historySentinel} aria-hidden="true" />
          {loadingHistory && (
            <p
              role="status"
              className="flex justify-center py-3 text-muted-foreground"
            >
              <Loader2 size={14} className="animate-spin" aria-hidden="true" />
              <span className="sr-only">Loading earlier conversations</span>
            </p>
          )}
        </nav>
      </aside>
      {!embedded && (
        <div
          role="separator"
          aria-label="Resize history"
          aria-orientation="vertical"
          aria-valuemin={180}
          aria-valuemax={maximum}
          aria-valuenow={history ? width : 20}
          tabIndex={0}
          className="absolute inset-y-0 right-0 z-10 w-2 touch-none border-r text-muted-foreground hover:bg-muted focus-visible:outline focus-visible:outline-2"
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onKeyDown={onKeyDown}
        >
          <button
            type="button"
            aria-label={
              history ? "Collapse conversations" : "Expand conversations"
            }
            title="Drag to resize; click to toggle history"
            aria-expanded={history}
            onClick={(event) => {
              if (event.detail !== 0 && drag.current.moved) {
                drag.current.moved = false;
                return;
              }
              onToggle();
            }}
            className={`flex h-full w-full items-center justify-center hover:text-foreground focus-visible:outline focus-visible:outline-2 ${history ? "cursor-col-resize" : "cursor-pointer"}`}
          >
            {history ? <ChevronLeft size={12} /> : <ChevronRight size={12} />}
          </button>
        </div>
      )}
    </div>
  );
}

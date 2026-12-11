# Chat-based document resolution

The homepage opens a full-height conversation with a fixed composer. A student can write an academic-document question, use a suggested prompt, or choose their institutions directly. The browser recognizes common institution phrases, the application stage, and explicit academic status. The student confirms institution matches and case details before the API admits a signed-in research job. Unknown details remain open for clarification.

The conversation anchors the student’s turn and displays the existing job’s queued, running, and terminal states. The resolution keeps official evidence next to each sourced action. A follow-up can ask about sources, next steps, or an alternative document. A changed stage or academic status opens a confirmation and can run a revised check with the same institutions. The final result uses the existing evidence and policy engine. [shadcn Chat](https://ui.shadcn.com/docs/ai-elements/base/chat) · [Message Scroller source and API](https://ui.shadcn.com/docs/components/base/message-scroller)

## Data handling

Free-text messages stay in current page memory. The user can explicitly search a short institution hint in the first-party registry. The backend receives the existing structured request with confirmed institution IDs, stage, and status. The tab stores only the existing session credentials and structured case fields plus job references needed to reopen or delete checks. The sanitized share excludes message history. Clearing the plan deletes the tab’s tracked jobs and revokes their shares.

## Scope

This implements the first chat slice of the proposed intelligence-first product. The current resolver continues to support two stages and one confirmed academic status. Broader document and program context, independent academic-state dimensions, model-assisted intake, additional retrieval and policy reconciliation, and acquisition views still need their own backend slices. The Delhi replay remains available from the conversation.

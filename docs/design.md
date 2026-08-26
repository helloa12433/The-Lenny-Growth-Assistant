# Design Specification: Lenny Growth Assistant

## 1. UX/UI Principles
- **Clarity & Grounding First:** Source citations and evidence attribution are prominently displayed so users can immediately trust generated recommendations.
- **Context Preservation:** Chat history and generated artifacts exist in a side-by-side workspace layout to avoid switching screens.
- **Responsive Simplicity:** Modern dark-mode aesthetic with clean borders, vibrant accent colors, and smooth micro-transitions.

---

## 2. Information Architecture
```text
┌─────────────────────────────────────────────────────────────────────────────────┐
│ Top Navigation: Logo | Active Session Title | Model Badge (Ollama/Anthropic)    │
├───────────────────────────────┬─────────────────────────────────────────────────┤
│ Left Pane (Chat View - 50%)   │ Right Pane (Artifact Viewer - 50%)              │
│ ┌───────────────────────────┐ │ ┌─────────────────────────────────────────────┐ │
│ │ Sidebar (Session History) │ │ │ Tab Bar: [ Markdown Essay | HTML Page ]     │ │
│ ├───────────────────────────┤ │ ├─────────────────────────────────────────────┤ │
│ │ Chat Thread               │ │ │ Native Render Pane / Sandboxed Iframe       │ │
│ │ - User Query              │ │ │                                             │ │
│ │ - Assistant Response      │ │ │                                             │ │
│ │   [ Source Badges ]       │ │ │                                             │ │
│ ├───────────────────────────┤ │ │                                             │ │
│ │ Input Bar & Send Button   │ │ │                                             │ │
│ └───────────────────────────┘ │ └─────────────────────────────────────────────┘ │
└───────────────────────────────┴─────────────────────────────────────────────────┘
```

---

## 3. Layout Component Breakdown

### Sidebar
- Contains "New Chat" action button.
- Displays past session list ordered by creation timestamp.
- Highlights current active session.

### Main Chat Thread (`ChatBox.jsx` & `MessageItem.jsx`)
- **User Messages:** Right-aligned bubbles styled with dark grey background and rounded corners.
- **Assistant Messages:** Left-aligned bubbles styled with subtle dark surface background, markdown formatting, and source citation pills.

### In-App Artifact Viewer (`ArtifactViewer.jsx`)
- Toggles between open artifacts.
- Supports two native views:
  - **Markdown View:** Formatted essay text with styled headers, blockquotes, and bold key takeaways.
  - **HTML View:** Native web view rendered inside a sandboxed iframe.

---

## 4. Interaction States

| State | Visual Behavior | Trigger |
|---|---|---|
| **New Chat** | Clears message thread, initializes new session UUID, resets active artifact. | User clicks "New Chat" button in sidebar. |
| **User Message** | Appends user message bubble to chat thread immediately. | User submits input form. |
| **Loading State** | Shows animated typing indicator bubble with subtle pulsing dots. | Request pending backend response. |
| **Assistant Response** | Renders markdown response text and appends clickable source badges. | Backend returns message payload. |
| **Error State** | Displays red error toast / alert banner with retry guidance. | Network failure or 5xx backend status. |
| **Insufficient Evidence** | Displays clean refusal card: *"I don't have enough relevant information in the Lenny transcript knowledge base to answer that reliably."* | Retrieval returns no relevant chunks. |

---

## 5. Source / Citation Presentation
- Sources are rendered directly beneath assistant messages as interactive badge pills.
- **Format:** `[ Guest Name (source_type) ]`
- **Styling:** Subtle indigo/violet border with pill radius, highlighting guest authority.

---

## 6. Ship 30 & HTML Artifact Viewer Behavior
- When `generate_ship30_essay` or `generate_artifact` tool completes:
  1. Backend returns artifact metadata JSON payload.
  2. Frontend automatically slides open the right-hand Artifact Viewer panel.
  3. Renders the generated content with active tab focus.

---

## 7. Responsive Behavior & Layout Breakpoints
- **Desktop (`>= 1024px`):** Dual-pane side-by-side layout (Chat + Artifact Viewer 50/50 split).
- **Tablet (`768px - 1023px`):** Collapsible sidebar; side-by-side layout preserved for chat and viewer.
- **Mobile (`< 768px`):** Stacked full-width view with tab toggle between Chat view and Artifact view.

---

## 8. Accessibility & Typography
- **Typography:** Modern sans-serif font stack (`Inter`, `system-ui`, `-apple-system`).
- **Color Contrast:** Text-to-background contrast ratio exceeds WCAG AA standards (high-contrast white text on dark surface `#0f172a` / `#1e293b`).
- **Form Controls:** All interactive buttons and inputs feature explicit `aria-label` attributes and focus outlines.

---

## 9. Design Trade-Offs
- **Pure CSS over Tailwind:** Built using vanilla CSS custom properties to eliminate heavy build toolchain overhead while maintaining full control over animations and iframe styling.

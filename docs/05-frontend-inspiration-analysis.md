# 05 - Frontend Inspiration Analysis

Date: 2026-12-07
Source image: `frontend/Inspiration_frontend.webp` (WEBP, 1504 x 1128 px, ~126 KB)
Status: analysis captured before any frontend implementation.

> Note: the image was read with a vision-capable model. Very small labels may be
> misread; layout, color, and component structure are the reliable parts.

---

## 1. What the image shows

### Screen type
A desktop instant-messaging / team-collaboration UI in the visual family of
Slack and Discord. The active conversation is a group chat titled **"Design chat"**
with **"23 members, 10 online"**. It supports text, reactions, image attachments,
voice messages / audio waveform, file sharing, a member list, and search.

### Overall layout
- A large **dark rounded app frame** sits on a **light lavender background with
  white topographic contour lines**.
- Inside the frame, a **three-column workspace**:
  1. **Far-left dark navigation rail** (~60-80 px): logo plus icon+label items.
  2. **Chat list pane** (~25-30% width): search field and a scrollable conversation list.
  3. **Center active thread** (~40-45% width): header, message stream, bottom composer.
  4. **Right info panel** (~20-25% width): stacked **Group Info / Files** and
     **23 members** panels.
- The outer frame has a generous corner radius (~20 px); the content panels are
  white and lifted with soft shadows.

### Navigation rail (visible items)
- Logo: white geometric triangle near the top.
- Items (icon + small label):
  - **All chats** (orange unread badge "43")
  - **Work** (folder icon, orange badge "4"; appears selected/highlighted)
  - **Friends**
  - **News**
  - **Archive chats**
  - **Profile**
  - **Edit**
  - **Log out**
- Circular coral/orange badges with white numbers are used for unread counts.

### Chat list pane
- Pill-shaped search input with magnifier icon and placeholder **"Search"**.
- Rows contain: circular avatar, bold name, truncated preview, right-aligned
  timestamp, optional star, optional unread badge, optional blue verified check.
- Readable examples from the image:
  - "Design chat" / "Jessie Rollins sent…" / "4m" / badge "1"
  - "Osman Campos" / "You: Hey! We are read…" / "20m"
  - "Jayden Church" / "I prepared some varia…" / "1h"
  - "Jacob Mcleod" / "And send me the proto…" / "10m" / badge "3"
  - "Jasmin Lowery", "Zaid Myers", "Conner Garcia" with blue checks
  - "Anthony Cordanes" / "What do you think?" / "1d"
  - "Vanessa Cox" / "Voice message" / "2d"

### Center thread
- Header: bold **"Design chat"**, subtitle **"23 members, 10 online"**, with
  header action icons.
- Received messages: left-aligned, light gray-blue bubbles.
- Sent messages: right-aligned, saturated purple/indigo bubbles.
- Message metadata: sender name, body, reactions (emoji + count), timestamps.
- Visible thread content:
  - Jasmin: "I added new flows to our design system. Now you can use them for
    your projects!" with thumbs-up reaction "4" and "09:20".
  - Alex Hunt: "Hey guys! Important news!" / "Our intern @jchurch has
    successfully completed his probationary period and is now part of our team!"
    with fire "5" and star "4" reactions, "09:24".
  - Sent bubble: "Jaden, my congratulations! I will be glad to work with you on
    a new project 😊" with reaction "10", "09:27".
  - Image attachment (meeting room photo) with play overlay and "10 09:30".
  - Jessie Rollins audio message: purple play button, blue waveform, "0:15",
    "09:30".
- Composer: paperclip icon, placeholder **"Your message"**, microphone icon,
  paper-plane send button.

### Right panel
- **Group Info** with a **Files** subsection:
  - "265 photos", "13 videos", "378 files", "21 audio files", "45 shared links",
    "2 589 voice messages".
- **23 members** roster:
  - "Tanisha Combs admin", "Alex Hunt", "Jasmin Lowery", "Max Padilla",
    "Jessie Rollins", "Lukas Mcgowan", etc.
- Each panel has a close (X) button and collapsible chevrons.

---

## 2. Visual language

### Colors (approximate)
| Role | Color |
|---|---|
| Outer canvas | light lavender `#E6DEFA` with white contour lines |
| App frame / nav rail | near-black `#121212` |
| Content surfaces | white `#FFFFFF` |
| Active list row | very pale lavender `#F0F0FF` |
| Received bubble | light gray-blue `#F1F3F5` |
| Sent bubble / primary accent | purple-indigo `#6C5CE7` – `#7C4DFF` |
| Primary text | charcoal `#1A1A1A` |
| Secondary text/timestamps | gray `#666666` |
| Unread badges | coral/orange-red `#FF5E50` |
| Verified checks | blue |
| Avatars | varied accent colors: black, red, yellow, pink |

### Typography
- Clean geometric sans-serif (Inter-like).
- Large bold conversation title; smaller gray subtitle.
- Bold chat-list names and sender names; regular gray previews/metadata.
- Right-panel headings bold; file/member metadata regular gray.
- Small "admin" label beside the admin member name.

### Shape, spacing, depth
- Outer frame radius ~20 px; bubbles ~12-16 px; search input ~8-10 px;
  avatars circular.
- Airy spacing, generous padding, minimal hard borders.
- Separation mainly through surface color and soft shadows.
- Split light/dark contrast: dark nav shell + white content panels.
- Playful but professional: topographic pattern, varied avatar colors, emoji
  reactions, audio waveform, image attachment.

### Mood
Clean, modern, collaborative, organized, slightly playful. It reads as a polished
productivity/chat product rather than a clinical or hospital system.

---

## 3. What to borrow for the Medical Chatbot frontend

The inspiration is a chat product, which maps naturally onto this app:

1. **Left navigation rail** → primary app navigation:
   - Cases, Active Chat, Leaderboard, Profile, Log out.
   - Keep the dark rail + icon/label pattern; badges can indicate new cases or
     unfinished attempts.
2. **Chat list pane** → **clinical case list**:
   - Search by title/specialty/difficulty.
   - Each row: case avatar/illustration, title, short description, difficulty
     badge, specialty tag, and status (new/in progress/completed).
   - Do not replace the chat metaphor entirely; "case conversations" are intuitive.
3. **Center thread** → **AI-patient consultation**:
   - Left bubbles: AI patient/clinical system.
   - Right bubbles: student questions/actions.
   - Composer for free-text questions; optional mic later.
   - Header: case title, difficulty, specialty, session status, end-session action.
4. **Right panel** → **case brief + live assessment**:
   - Top: case snapshot (demographics, presenting complaint, vitals if exposed).
   - Middle: rubrics / evidence checklist / red flags discovered.
   - Bottom: memory insights ("you previously missed X") and final diagnosis form.
   - After submission, this panel becomes the score breakdown:
     diagnosis score, process score, total, rubric bars, strengths, improvements.
5. **Reactions / badges** → use sparingly:
   - "verified" for instructor-approved content or correct diagnosis.
   - status pills for attempt states rather than emoji reactions.
6. **Audio waveform component** → optional later for voice-based history taking;
   keep the visual pattern in mind but do not build audio in the first pass.
7. **Outer lavender topographic canvas** → adapt to a calm medical motif:
   - light lavender or pale clinical blue background with subtle contour/ECG-like
     lines, dark rounded app shell, white content surfaces.
8. **Responsive behavior**:
   - Desktop: 3-column workspace.
   - Tablet: collapse right panel into a drawer.
   - Mobile: nav rail becomes bottom bar; case list and chat become separate
     views; scoring panel becomes a bottom sheet.

### Proposed design tokens (first pass)
- Background canvas: `#E9E4FF` (or pale clinical `#EAF2FF` if we want less purple)
- Shell: `#141414`
- Surface: `#FFFFFF`
- Accent: `#6C5CE7` (purple) with a secondary clinical teal `#14B8A6` for
  success/score states
- Danger/unread: `#FF5E50`
- Text: `#1A1A1A`; muted: `#6B7280`
- Border: `#ECECF3`
- Radius: 20 px shell, 16 px cards, 12 px bubbles, 10 px inputs
- Shadow: soft, low-opacity, large blur
- Font: Inter (fallback system sans)

---

## 4. Open design decisions

1. Should the frontend **closely replicate** this chat layout, or use it as a
   loose direction with a more clinical identity?
2. Keep the **dark nav + light content** split, or go all-light for a calmer
   medical feel?
3. Frontend stack: React + Vite + TypeScript + Tailwind is the default proposal
   unless you prefer Next.js or something else.
4. Scope of first frontend pass:
   - Auth (login/register)
   - Case list + case detail
   - Chat with AI patient
   - Diagnosis submission + score panel
   - Leaderboard
   - Profile/logout
5. Do we need a separate "case brief" page, or keep everything in the right
   panel of the chat workspace?

These are intentionally not decided yet; the next step is to confirm direction
before scaffolding.

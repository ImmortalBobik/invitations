# Приглашения: personalised invitations

Pick guests, pick a template, get one finished invitation picture per guest, with the name
already placed nicely. The look is borrowed from the couple's wedding site.

Live: https://immortalbobik.github.io/invitations/

## Run it

```bash
npm start
```

Then open http://localhost:5173. No `npm install` is needed: the app has no dependencies.
Opening `index.html` by double-click does not work, because browsers block ES modules on `file://`.

It is a plain static site, so it can also be hosted anywhere (GitHub Pages, Vercel, Netlify).

## Ready-made templates

Five templates come built in, rebuilt from the couple's invitation design:

| Template | For |
| --- | --- |
| Русский · Вы | one guest, formal "Ждем Вас" |
| Русский · вас | couples and families, "Ждем вас" |
| Deutsch · Sie | formal German, one guest or a couple |
| Deutsch · du | informal German, one guest |
| Deutsch · ihr | informal German, couples and families |

The text is drawn by the app (`js/builtin.js`), so it stays sharp and every line can be changed in
the template editor under **Текст приглашения**. If one is deleted, **Вернуть готовые шаблоны** in
the catalogue brings it back.

**Оформление**, above the templates, switches the background of all ready-made templates at once.
Finished invitations are 1800 × 2532 px with any of them.

| Design | Picture |
| --- | --- |
| Оригинал | `templates/floral.jpg`: the original card with the text removed. Only a 300 px copy of it existed, so it was upscaled with Real-ESRGAN (a mix of the x4plus and x4plus-anime models) |
| Бохо, Зеркально, Гирлянда, Эвкалипт | Drawn from scratch by `tools/backgrounds.py` in the same style: pampas, dried palm fans, garden roses, orchids, coral fern, eucalyptus |

To change or add a drawn design, edit `tools/backgrounds.py` and run `python tools/backgrounds.py`
(needs `pip install playwright pillow` and Chrome or Edge). It rewrites the JPGs in `templates/`
and the previews in `templates/thumbs/`, and reports whether anything ended up where the text goes.
New designs also need an entry in `BACKGROUNDS` in `js/builtin.js`.

## Guest list links

A link like `https://…/invitations/#guests=…` carries the whole guest list (names, groups,
он/она/пара, notes), compressed, in the part after `#`. Browsers never send that part to the
server, so the list is not stored online, only in the link. Opening the link adds the guests to the
app in that browser. **Ссылка на список** in the guest panel makes such a link from the current
list, for example to move to a phone.

## How it works

1. **Гости → + Добавить**: paste names (one per line), or load the Word list. In a `.docx` file,
   numbered paragraphs become guests and the plain lines between them become groups. Notes in
   brackets or after a dash ("(папа Пети) Олег", "Юля – именинница") are moved to a note and
   stay off the invitation.
2. Check **он / она / пара** next to each name. It picks "Дорогой / Дорогая / Дорогие". The app
   guesses it, and one click changes it. Select two guests and press **Объединить в пару** to
   make one invitation for a couple.
3. Use a ready-made template, or **Свой шаблон** to upload another picture (PNG/JPG, Canva export).
   - Drag the dashed **имя** frame to where the name goes.
   - If the picture already has a sample name in it, tick **Закрасить** to paint over it.
   - Set the greeting for him / her / a couple, the font (or upload your own), size, colour
     (with an eyedropper), letter spacing and alignment.
   - Try short and long sample names at the bottom and watch the result live.
4. Tick guests, select a template, press **Создать**.
5. **Готовые**: download one, share one (on a phone), or download everything as a ZIP. Click a
   picture to fix one invitation by hand (text, size, position, one or two lines).

## Fitting names

For every guest the app tries font sizes from 100% down to the template's minimum, one or two
lines, and small sideways shifts. It keeps the option that touches nothing on the picture
(flowers, other text) and changes the design least. "Drawn" pixels are anything that clearly
differs from the paper colour around the name frame. Turn on **Показать, что программа считает
рисунком** in the template editor to see that map.

Each result gets a status:

| Status | Meaning |
| --- | --- |
| Отлично | Name sits in the frame exactly as designed |
| Подогнано | Made smaller, shifted or split into two lines, but clear of the picture |
| Проверьте | No clean spot found within the limits: look at it and fix it by hand |
| Вручную | Adjusted by hand |

## Where the data lives

Guests, templates, uploaded fonts and results are stored in **this browser's** IndexedDB.
Nothing is uploaded anywhere. A different browser or device starts empty, and clearing the
site data erases everything.

| Path | What |
| --- | --- |
| `index.html`, `styles.css` | Page, dialogs, styles |
| `js/app.js` | Guest list, catalogue, results, ZIP export |
| `js/editor.js` | Template editor (name frame, fonts, colours, fitting limits) |
| `js/fixer.js` | "Поправить" dialog for a single invitation |
| `js/render.js` | Background analysis, name fitting, drawing |
| `js/builtin.js`, `templates/` | Ready-made templates: text layers, backgrounds and their previews |
| `tools/backgrounds.py` | Draws the floral backgrounds (SVG, rendered to JPG) |
| `js/guests.js` | List parsing, Word import, он/она/пара guessing |
| `js/store.js` | IndexedDB storage |
| `serve.js` | Tiny local static server |

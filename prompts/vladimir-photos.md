# Фотографии Владимира

Фотореалистичный набор для трёх сцен. Снимки сделаны встроенным ImageGen. Эталон личности — `profile_1.jpg`, эталон сцены свидания — `calm.jpg`.

## `scenarios/first_message/vladimir/images/profile_1.jpg`

```text
Use case: photorealistic-natural. Create one photograph for a Russian dating simulator profile. This is photo 1 and the facial identity reference for Vladimir, a fictional 35-year-old backend engineer. Casual candid half-body portrait by a quiet cafe window, caught just after he looked up from his black coffee. Medium brown short naturally wavy hair with a slight side part, one unruly strand above his right temple, grey-green eyes, straight distinctive nose with a slightly wider bridge, strong gently rounded jaw, short naturally uneven brown stubble with a couple of lighter hairs, small subtle scar on the outside edge of his left eyebrow, natural warm fair skin and a couple of faint visible expression lines. Physically fit with natural proportions and slightly broad shoulders. Wearing a charcoal crew-neck sweater over a light grey T-shirt, no glasses. A tiny relaxed asymmetric smile and intelligent, unshowy warmth. Looks 35. Natural window light, everyday contemporary atmosphere, muted colors, real pores and fabric, honest smartphone-picture realism, slight depth of field, no beauty retouch, no fashion pose. Square composition, his face and shoulders centered and his entire head comfortably inside the center square with headroom, face in upper-middle, enough room around him for profile card UI. One subject only. Raw image only, no lettering, no graphics, no borders, no watermark.
```

Для карточки анкеты верхний левый угол первого снимка затемнён. К исходному портрету применяется правка:

```text
Use case: precise-object-edit. Input image 1 is the exact dating profile photo to edit. Make one localized photographic correction only: darken the small bright part of the cafe window at the extreme upper left (roughly x=0–22%, y=0–19% of the image) into a natural muted bluish-grey shadow, as if the top of the window is in the shadow of its frame. Leave enough contrast for a white text label later, but do not add text or a graphical gradient. Blend the change into the real window reflections; preserve the rest of the photo, the same man Vladimir with the identical face, skin, expression, hair, clothes, body and proportions, all other lighting, full scene, square framing and placement. This is the same photo with only the top-left light patch tamed. No type, logo, badge, border, or interface.
```

## `scenarios/first_message/vladimir/images/profile_2.jpg`

Прикрепить `scenarios/first_message/vladimir/images/profile_1.jpg` как эталон лица.

```text
Use case: photorealistic-natural. Dating-profile lifestyle photo number two, a candid snapshot from a friend's phone after a weekend bike ride. Input image 1 is the facial identity reference for the same fictional 35-year-old Vladimir. Match the reference's facial structure, hair color and hairline, grey-green eyes, straight nose, eyebrow detail, jaw, uneven short stubble, age and real skin texture. Keep him instantly recognizable. One subject only. Photorealistic human snapshot. Raw square photo, no UI, words, lettering, watermark, borders or logos. A quiet paved riverside embankment, reeds and water, low angled late-afternoon light. Vladimir standing relaxed next to a realistic dark gravel bicycle, one hand resting on the handlebar, navy cycling windbreaker and dark trousers, helmet clipped to the handlebar so hair and face are visible. Looking casually toward the photographer with an easy open expression. Framed from mid thigh upwards so head, torso and a meaningful visible part of the bicycle are all in the center square, with generous headroom. Natural light, imperfect documentary spontaneity, distinguish this camera angle and clothing from the reference portrait. No brand lettering.
```

## `scenarios/first_message/vladimir/images/profile_3.jpg`

Прикрепить `scenarios/first_message/vladimir/images/profile_1.jpg` как эталон лица.

```text
Use case: photorealistic-natural. Dating-profile lifestyle photo number three, a quiet candid camping portrait from a friend's phone. Input image 1 is the facial identity reference for the same fictional 35-year-old Vladimir. Match the reference's facial structure, hair color and hairline, grey-green eyes, straight nose, eyebrow detail, jaw, uneven short stubble, age and real skin texture. Keep him instantly recognizable. One subject only. Photorealistic human snapshot. Raw square photo, no UI, words, lettering, watermark, borders or logos. Early morning beside a small river, a slate-green domed tent and a rust-colored sleeping mat in the softly blurred background. Vladimir sits near a compact safe camp stove brewing coffee in a small metal moka pot, wearing a faded olive fleece over a neutral shirt, sleeves slightly rumpled. His face is comfortably visible from three quarters, turned partway toward his friend, mild private smile. Medium-wide frame, face in the upper-middle of the square, head and shoulders away from edges, stove safely on a flat stable surface. Cool river daylight with a little warmth on his face, realistic everyday texture and no commercial polish.
```

## `scenarios/first_call/vladimir/images/call.jpg`

Прикрепить `scenarios/first_message/vladimir/images/profile_1.jpg` как эталон лица.

```text
Use case: identity-preserve. Create a fresh contact portrait for the first phone call scene, square raw photo for an incoming/outgoing call screen. Input image 1 is the facial identity reference for the same fictional 35-year-old Vladimir. Match the reference's facial structure, hair color and hairline, grey-green eyes, straight nose, eyebrow detail, jaw, uneven short stubble, age and real skin texture. Keep him instantly recognizable. One subject only. Photorealistic human snapshot. Raw square photo, no UI, words, lettering, watermark, borders or logos. Modern casual portrait of Vladimir at home at dusk. Face is the focus, neutral pleasant recognizing gaze, chest-up, muted blue-gray henley, warm reflected lamp and indistinct bookshelf behind him, straightforward authentic selfie camera perspective without mirror or phone. Place the entire head high enough that eyes and mouth are above the lower 40 percent of the picture. Leave generous space below the chin, with shoulders and torso across the bottom for a separately rendered screen overlay. Natural complexion, believable smartphone contact photo, no added interface.
```

## `scenarios/first_date/vladimir/images/calm.jpg`

Прикрепить `scenarios/first_message/vladimir/images/profile_1.jpg` как эталон лица.

```text
Use case: identity-preserve. Create a standalone square reference photo for the first date scene and all its expression variants. Input image 1 is the facial identity reference for the same fictional 35-year-old Vladimir. Match the reference's facial structure, hair color and hairline, grey-green eyes, straight nose, eyebrow detail, jaw, uneven short stubble, age and real skin texture. Keep him instantly recognizable. One subject only. Photorealistic human snapshot. Raw square photo, no UI, words, lettering, watermark, borders or logos. The same man Vladimir seated opposite the camera at a small riverside cafe at dusk, viewed from his date's eye level, centered chest-up. Dark forest-green corduroy overshirt over an oatmeal crewneck, one hand resting low near a matte dark-blue ceramic coffee mug on a wooden table, hands at the very bottom edge, unposed relaxed posture. Background fixed for future expression edits: a softly blurred rain-speckled cafe window at left with cool blue twilight and a single warm pendant lamp at upper right, muted walnut wall, no visible other people. Soft amber practical light on the face mixed with cool window fill, distinct face details and natural pores. Calm, attentive, mildly reserved neutral expression, listening, both eyebrows at rest, lips gently closed, steady eye contact, relaxed eyes, no smile. Entire head visible with moderate headroom, clear facial expressions at phone size, authentic first-date photograph.
```

## Остальные эмоции свидания

Для каждого кадра прикрепить `scenarios/first_date/vladimir/images/calm.jpg`. К общему запросу добавить выражение из таблицы и сохранить снимок под указанным именем.

```text
Use case: identity-preserve. Edit image 1, the exact first-date cafe photo of fictional Vladimir, 35. Return one full square photograph of the same instant and camera framing with only Vladimir's facial expression changed. Preserve his exact unique facial identity, grey-green eyes, brown wavy hairstyle, stubble, age, face contour, head scale and center, angle, shoulders, hands, corduroy overshirt and oatmeal shirt. Keep the same matte blue mug, rain-splashed window at left, walnut wall, warm lamp at upper right, light direction, colors and exposure. The body, room, crop and composition should look like adjacent frames from the identical camera. Natural subtle facial anatomy, real skin pores and restrained emotion readable at mobile size. No writing, symbols, labels, decorative effects or watermark.
```

| Файл | Выражение |
| --- | --- |
| `tired.jpg` | Tired after a long day, still listening. Slightly heavier upper eyelids, a low soft gaze visibly dipped below the camera and a relaxed slightly parted mouth. Eyebrows at rest, easy jaw, no smile, anger, tears or sleep. Quiet believable fatigue. |
| `irritated.jpg` | Restrained irritation at a presumptuous comment. Both eyebrows lower and pull inward, a clear small vertical furrow between them, slightly narrowed direct gaze, lips firmly closed and pressed thin, clear tense jaw. No shouting, bared teeth, theatrical rage or grotesque grimace. |
| `hurt.jpg` | Quietly hurt by a tactless remark and trying not to show it. Inner eyebrows raised together in a small inverted-V, eyes searching and slightly glossy but NO falling tears, corners of closed mouth slightly down, jaw still. Vulnerable and steady rather than angry or crying. |
| `closed.jpg` | Emotionally withdrawn, no longer engaging. Eyes clearly looking sideways and downward away from the viewer, lowered eyelids, straight closed lips, brows untroubled and face still like he just stopped replying. Preserve his head position and body. Distinct from fatigue because the gaze deliberately avoids eye contact. |
| `guarded.jpg` | Wary and appraising, deciding whether he trusts what he heard. One eyebrow is visibly lifted while the other remains level, focused slightly narrowed direct eyes, closed relaxed lips with an almost imperceptible asymmetric quizzical tension. No symmetrical frown, no anger and no smile. |
| `warming.jpg` | Softening in response to a considerate remark. Relaxed jaw and brows, warm direct attentive eyes, very small closed-lip smile lifting both mouth corners, no visible teeth. Clearly warmer than calm, still understated and a little shy. |
| `smiling.jpg` | Genuinely smiling in response to an appealing idea. A natural clear broad warm smile with cheeks lifted and slight crinkles at the outer eye corners, direct soft gaze with eyes still open, upper teeth visible just a little. Distinct from a small closed-lip smile and from open laughter. |
| `laughing.jpg` | A candid genuine laugh caught in the middle. Both eyes naturally scrunched nearly shut, cheeks high, open joyous mouth showing normal upper teeth, a tiny upward lift at the chin is the only permissible pose change, happy relaxed brows. Keep face proportions and years the same. No exaggerated jaw, no staged grin. |
| `tears.jpg` | Moved in a quiet vulnerable moment, trying to stay composed. Both eyes visibly watery, realistic wet lower eyelids, inner eyebrows slightly raised, faint redness by the eyes, a single small clear tear tracking down one cheek and lips softly held together. Same light and framing, no sobbing, no injury, no exaggerated tear streams. |

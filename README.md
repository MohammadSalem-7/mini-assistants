# mini-assistants

Small desktop assistants for Windows. Each one is a character that lives on your screen, walks around, and does things when you type to it: plays music from your folders, opens apps and files, sets timers and reminders, controls the volume, keeps notes, shows the weather, and shuts the PC down. Anything it doesn't know is passed to a language model through your own API key.

All characters share one codebase. Each folder in `characters/` holds the name, images and dialect of one character. Included: `medo` (Egyptian), `hamouda` (Palestinian) and `shafik` (Egyptian).

## Run

    run.bat medo
    run.bat hamouda
    run.bat shafik

Needs Python 3.12 or newer. User data is saved in `data/<character>`.

## Build

    build_all.bat

Builds one exe per character into `dist`.

## Updates

The assistant checks GitHub Releases for a new version on startup, or from Settings > Updates. It asks before downloading, verifies the file, and replaces itself. Your data is not touched.

## New character

1. Copy `characters/hamouda` to `characters/<id>`.
2. Put the images in `assets`, named after the skin: `<skin>.png`, `<skin>_blink.png`, `<skin>_walk1.png`, `<skin>_walk2.png`. Only the first is required.
3. Edit `character.json`:
   - `id`, `name`, `name_en`, `owner`, `owner_en`: names used in messages
   - `exe`: output file name, `registry`: startup entry name
   - `hotkey`: one letter, used as Ctrl+Alt+letter
   - `timezone`: for example `Africa/Cairo`
   - `model_dialect`: the dialect the language model replies in
   - `default_skin` and `skins`: each skin has a `label`, and `step` (pixels per move) if it walks
4. `dialect.json`: replaces messages. The key is the original Egyptian text, the value is the new text. Anything missing stays Egyptian.
5. `commands.json`: `dialect` maps words you say to the commands the program understands, `cancel` and `other` add extra words.
6. Run `run.bat <id>`. `build_all.bat` picks the new folder up automatically.

## License

All rights reserved. See `LICENSE`.

## Contact

Developer: Mohammed Salem
https://mohammadsalem-7.github.io/me/

---

# مساعدين صغيرين

مساعدين صغيرين لويندوز. كل واحد شخصية بتعيش على الشاشة وتمشي وتنفذ اللي تكتبه لها: تشغل أغاني من فولدراتك، وتفتح برامج وملفات، وتضبط تايمر وتنبيهات، وتتحكم في الصوت، وتسجل ملاحظات، وتجيب الطقس، وتقفل الجهاز. أي حاجة مش فاهماها بتبعتها لموديل لغة بمفتاحك إنت.

الكود واحد لكل الشخصيات، وكل مجلد في `characters/` فيه اسم وصور ولهجة شخصية. الموجود: `medo` (مصري) و`hamouda` (فلسطيني) و`shafik` (مصري).

## التشغيل

    run.bat medo
    run.bat hamouda
    run.bat shafik

لازم Python 3.12 أو أحدث. بيانات المستخدم بتتحفظ في `data/<الشخصية>`.

## البناء

    build_all.bat

بيبني exe لكل شخصية في مجلد `dist`.

## التحديثات

المساعد بيتحقق من إصدار جديد على GitHub Releases عند التشغيل، أو من الإعدادات > التحديثات. بيسأل قبل ما ينزّل، وبيتأكد من الملف، وبيبدّل نفسه. بياناتك مش بتتلمس.

## شخصية جديدة

1. انسخ `characters/hamouda` باسم `characters/<id>`.
2. حط الصور في `assets` باسم الشكل: `<skin>.png` و`<skin>_blink.png` و`<skin>_walk1.png` و`<skin>_walk2.png`. الأولى بس هي المطلوبة.
3. عدّل `character.json`:
   - `id` و`name` و`name_en` و`owner` و`owner_en`: الأسماء المستخدمة في الرسايل
   - `exe`: اسم الملف الناتج، و`registry`: اسم بدء التشغيل مع ويندوز
   - `hotkey`: حرف واحد، بيتحول لـ Ctrl+Alt+الحرف
   - `timezone`: مثلاً `Africa/Cairo`
   - `model_dialect`: اللهجة اللي الموديل يرد بيها
   - `default_skin` و`skins`: كل شكل له `label`، و`step` (البكسلات في كل حركة) لو بيمشي
4. `dialect.json`: بيبدّل الرسايل. المفتاح هو النص المصري الأصلي، والقيمة النص الجديد. اللي مش موجود بيفضل مصري.
5. `commands.json`: `dialect` بيحوّل كلامك للأوامر اللي البرنامج فاهمها، و`cancel` و`other` بيضيفوا كلمات.
6. شغّل `run.bat <id>`. و`build_all.bat` بيلقط المجلد الجديد لوحده.

## الحقوق

كل الحقوق محفوظة. التفاصيل في `LICENSE`.

## التواصل

المبرمج: محمد سالم
https://mohammadsalem-7.github.io/me/

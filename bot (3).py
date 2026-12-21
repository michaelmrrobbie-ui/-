import asyncio, io, json, os, re
import discord
from discord.ext import commands

# ========= الإعدادات =========
PREFIX = ""                 # بدون بريفكس: تكتب "حذف" مباشرة
COLOR = 0x8B5CF6
STAFF_ROLE = 1496173614435668090    # مسؤل التكت
TICKET_PANEL = 1584231237520720143  # روم فتح التكت
LOG_CHANNEL = 1584239511121166468   # روم اللوق
APPLY_CHANNEL = 1584233198890655824 # روم التقديمات
HIDDEN_FILE = "hidden_tickets.json"
TICKET_CATEGORY_ID = 1584227134958735380
OWNER_ROLE = 1565131318252150985
VERIFY_ROLE = 1566025789336457216
COUNTER_FILE = "tickets_data.json"
POINTS_FILE = "staff_points.json"
CLAIM_PREFIX = " claimed:"

# ========= الردود =========
class R:
    TICKET_FAIL = "صار خطأ وما انفتحت التذكرة."
    NO_PERM = "ما عندك صلاحية."
    CLOSING = "🔒 جاري قفل التذكرة..."
    HAS_TICKET = "عندك تذكرة مفتوحة: {c}"
    TICKET_HELLO = "أهلًا {u}، اكتب طلبك وبيرد عليك الفريق."
    OPENED = "✅ انفتحت تذكرتك: {c}"
    NO_TRANSCRIPT = "ما قدرت أحفظ النسخة، لهذا ما حذفت التذكرة. تأكد من روم اللوق."
    NO_MEMBER = "منشن العضو أو رد على رسالته."
    TICKET_ADDED = "✅ تمت إضافة {u}"
    TICKET_REMOVED = "✅ تمت إزالة {u}"
    TICKET_OWNER_LEFT = "صاحب التذكرة طلع من السيرفر."
    CALL = "{u} الفريق ينتظرك في تذكرتك."
    CALL_SENT = "✅ وصله النداء."

# المفتاح: (الاسم, الإيموجي)
SECTIONS = {
    "female": ("طلب توثيق", "<a:emoji_52:981598698876338236>"),
    "support": ("الدعم الفني", "<:__:1474324466329718886>"),
    "person": ("الشكوى على شخص", "<a:H80:992295141484281956>"),
    "rank": ("تقديم إدارة", "<a:823809824277266442:968074277922426910>"),
}

SECTION_ROLES = {
    "female": (VERIFY_ROLE,),
    "support": (STAFF_ROLE,),
    "person": (STAFF_ROLE,),
    "rank": (STAFF_ROLE, OWNER_ROLE),
}

HELP_TEXT = ("__تفضل، معاك الدعم الفني لعائلة يونان، كيف نقدر نساعدك؟__ "
             "<:__:1474324466329718886>")
REJECT_TEXT = (
    "### __<a:823809824277266442:968074277922426910> مرحبا يا عضونا العزيز "
    "<a:823809824277266442:968074277922426910>__\n"
    "نشكرك على اهتمامك ورغبتك في الانضمام إلى الطاقم الإداري، ولكن بعد مراجعة تقديمك وتقييمه، "
    "نعتذر منك، فقد تقرر عدم قبول طلبك في الوقت الحالي <:emoji_40:962989838137700352>\n\n"
    "### <a:812674845451092020:968074344007893002> __YONAN FAMILY__ "
    "<a:812674845451092020:968074344007893002>")
WAITING = "في الانتظار"

# ========= دوال مساعدة =========
def is_boss(member):
    return member == member.guild.owner or member.guild_permissions.administrator

def can_review(member):
    return is_boss(member) or any(r.id in role_ids("rank") for r in member.roles)

def load_hidden():
    try:
        with open(HIDDEN_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}

def save_hidden(data):
    with open(HIDDEN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f)

def load_points():
    try:
        with open(POINTS_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}

def add_point(user_id):
    data = load_points()
    key = str(user_id)
    data[key] = int(data.get(key, 0)) + 1
    tmp = POINTS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, POINTS_FILE)
    return data[key]

def get_points(user_id):
    return int(load_points().get(str(user_id), 0))

def claimed_by(ch):
    match = re.search(r"claimed:(\d+)", getattr(ch, "topic", None) or "")
    return int(match.group(1)) if match else None
def role_ids(key):
    return [r for r in SECTION_ROLES.get(key, ()) if r] or [STAFF_ROLE]

def info(ch):
    return re.match(r"owner:(\d+) type:(\w+)", getattr(ch, "topic", None) or "")

def owner_id(ch):
    t = info(ch)
    return int(t[1]) if t else None

def is_staff(member, ch):
    t = info(ch)
    if not t:
        return False
    if member == ch.guild.owner or member.guild_permissions.administrator:
        return True
    return any(r.id in role_ids(t[2]) for r in member.roles)

def next_number(cat):
    saved = 0
    try:
        with open(COUNTER_FILE, encoding="utf-8") as f:
            saved = int(json.load(f).get("last", 0))
    except (FileNotFoundError, ValueError):
        pass
    seen = [int(m[1]) for c in cat.channels if info(c) and (m := re.search(r"(\d+)$", c.name))]
    n = max([saved] + seen) + 1
    with open(COUNTER_FILE, "w", encoding="utf-8") as f:
        json.dump({"last": n}, f)
    return n

def picture(key):
    """ترجع (embed, file) أو (None, None) لو الصورة ناقصة"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{key}.jpg")
    if not os.path.exists(path):
        return None, None
    e = discord.Embed(color=COLOR)
    e.set_image(url=f"attachment://{key}.jpg")
    return e, discord.File(path, filename=f"{key}.jpg")

# ========= الأزرار والقوائم =========
class ComplaintModal(discord.ui.Modal, title="الشكوى على شخص"):
    user = discord.ui.TextInput(label="يوزر الشخص اللي تشتكي عليه", max_length=100)
    story = discord.ui.TextInput(label="شن صار؟", style=discord.TextStyle.paragraph,
                                 max_length=1000)
    when = discord.ui.TextInput(label="متى وفي أي روم؟", required=False, max_length=200)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, i):
        await i.response.defer(ephemeral=True)
        answers = [("يوزر المشتكى عليه", self.user.value), ("شن صار", self.story.value),
                   ("الوقت والروم", self.when.value)]
        try:
            await self.cog.open(i, "person", answers)
        except discord.HTTPException as x:
            print("ticket:", x)
            await i.followup.send(R.TICKET_FAIL, ephemeral=True)

class ApplyModal(discord.ui.Modal, title="تقديم إدارة"):
    name = discord.ui.TextInput(label="ما هو اسمك؟", max_length=100)
    age = discord.ui.TextInput(label="كم عمرك؟", max_length=10)
    country = discord.ui.TextInput(label="من أي بلد أنت؟", max_length=100)
    why = discord.ui.TextInput(label="لماذا تريد التقديم على الإدارة؟",
                               style=discord.TextStyle.paragraph, max_length=1000)
    time = discord.ui.TextInput(label="كم مدة تواجدك في السيرفر يوميًا؟", max_length=200)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, i):
        await i.response.defer(ephemeral=True)
        ch = i.guild.get_channel(APPLY_CHANNEL)
        fail = "ما قدرت أرسل تقديمك، بلغ الإدارة."
        if not ch:
            return await i.followup.send(fail, ephemeral=True)
        e = discord.Embed(title="📋 تقديم إدارة جديد", color=COLOR,
                          description=f"من: {i.user.mention}")
        for label, box in (("الاسم", self.name), ("العمر", self.age), ("البلد", self.country),
                           ("السبب", self.why), ("التواجد", self.time)):
            e.add_field(name=label, value=box.value, inline=False)
        e.set_footer(text=f"id:{i.user.id}")
        try:
            await ch.send(embed=e, view=ApplyDecide(self.cog))
        except discord.HTTPException as x:
            print("apply:", x)
            return await i.followup.send(fail, ephemeral=True)
        await i.followup.send("✅ تم إرسال تقديمك، الرجاء الانتظار حتى ترد الإدارة ⏳",
                              ephemeral=True)

class ApplyView(discord.ui.View):
    def __init__(self, cog, timeout=None):
        super().__init__(timeout=timeout)
        self.cog = cog

    async def interaction_check(self, i):
        if can_review(i.user):
            return True
        await i.response.send_message(R.NO_PERM, ephemeral=True)
        return False

class ApplyDecide(ApplyView):
    async def interaction_check(self, i):
        if can_review(i.user):
            return True
        await i.response.send_message(R.NO_PERM, ephemeral=True)
        return False

    @discord.ui.button(label="قبول", emoji="✅", style=discord.ButtonStyle.success,
                       custom_id="apply:accept")
    async def accept(self, i, button):
        await i.response.send_modal(AcceptModal(self.cog, i.message))

    @discord.ui.button(label="رفض", emoji="❌", style=discord.ButtonStyle.danger,
                       custom_id="apply:reject")
    async def reject(self, i, button):
        await i.response.defer(ephemeral=True)
        await self.cog.decide(i, i.message.id, REJECT_TEXT, "❌ تم الرفض")

class AcceptModal(discord.ui.Modal, title="قبول التقديم"):
    text = discord.ui.TextInput(label="الكلام اللي يوصل للعضو",
                                style=discord.TextStyle.paragraph, max_length=2000)

    def __init__(self, cog, message):
        super().__init__()
        self.cog, self.message = cog, message

    async def on_submit(self, i):
        await i.response.defer(ephemeral=True)
        await self.cog.decide(i, self.message.id, self.text.value, "✅ تم القبول")

class Panel(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        select = discord.ui.Select(
            custom_id="nova:open", placeholder="اختر خيار التذكرة",
            options=[discord.SelectOption(label=n, value=k, emoji=em)
                     for k, (n, em) in SECTIONS.items()])

        async def chosen(i):
            key = select.values[0]
            if key == "rank":
                await i.response.send_modal(ApplyModal(cog))
                return await i.message.edit(view=Panel(cog))
            if key == "person":
                await i.response.send_modal(ComplaintModal(cog))
                return await i.message.edit(view=Panel(cog))
            await i.response.defer(ephemeral=True, thinking=False)
            await i.message.edit(view=Panel(cog))
            try:
                await cog.open(i, key)
            except discord.HTTPException as x:
                print("ticket:", x)
                await i.followup.send(R.TICKET_FAIL, ephemeral=True)

        select.callback = chosen
        self.add_item(select)

class Confirm(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=30)
        self.cog = cog

    @discord.ui.button(label="تأكيد القفل", style=discord.ButtonStyle.danger)
    async def yes(self, i, button):
        await i.response.edit_message(content=R.CLOSING, view=None)
        await self.cog.close(i.channel, i.user)

class Controls(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    async def interaction_check(self, i):
        if is_staff(i.user, i.channel):
            return True
        await i.response.send_message(R.NO_PERM, ephemeral=True)
        return False

    @discord.ui.button(label="استلام التذكرة", emoji="💼", custom_id="nova:claim")
    async def claim(self, i, button):
        async with self.cog.lock:
            ch = i.channel
            already = claimed_by(ch)
            if already is not None:
                who = ch.guild.get_member(already)
                return await i.response.send_message(
                    f"التذكرة مستلمة بالفعل بواسطة {who.mention if who else f'<@{already}>'}.",
                    ephemeral=True)
            topic = ch.topic or ""
            await ch.edit(topic=f"{topic}{CLAIM_PREFIX}{i.user.id}")
            msg = await ch.fetch_message(i.message.id)
            embeds = list(msg.embeds)
            if embeds:
                card = embeds[-1]
                card.description = (card.description or "").replace(
                    "🛡️ المستلم: في الانتظار", f"🛡️ المستلم: {i.user.mention}")
                await msg.edit(embeds=embeds)
            points = add_point(i.user.id)
        await i.response.send_message(
            f"👁️ تم اكتساب نقطة بنجاح! مجموع نقاطك: **{points}**", ephemeral=True)
        await asyncio.sleep(5)
        try:
            await i.delete_original_response()
        except discord.HTTPException:
            pass

    @discord.ui.button(label="خيارات التذكرة", emoji="🗃️", custom_id="nova:options")
    async def options(self, i, button):
        e = discord.Embed(title="✦ YONAN FAMILY ・ خيارات التذكرة ✦", color=COLOR, description=(
            "اكتب الأمر هنا في التذكرة 👇\n\n"
            "➕ `add @عضو`\n➖ `remove @عضو`\n✏️ `name الاسم-الجديد`\n"
            "🔔 `call`\n🗑️ `delete`\n💬 `help`\n🙈 `hide` / `unhide`"))
        e.set_footer(text="YONAN FAMILY")
        await i.response.send_message(embed=e, ephemeral=True)

    @discord.ui.button(label="قفل", emoji="🔒", style=discord.ButtonStyle.danger,
                       custom_id="nova:close")
    async def close(self, i, button):
        await i.response.send_message("متأكد تبي تقفل التذكرة؟",
                                      view=Confirm(self.cog), ephemeral=True)

# ========= نظام التذاكر =========
class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot, self.lock, self.closing = bot, asyncio.Lock(), set()

    async def log(self, title, text, data=None):
        ch = self.bot.get_channel(LOG_CHANNEL)
        if not ch:
            return False
        e = discord.Embed(title=title, description=text, color=COLOR)
        try:
            if data is None:
                await ch.send(embed=e)
            else:
                await ch.send(embed=e, file=discord.File(io.BytesIO(data), "ticket.txt"))
            return True
        except discord.HTTPException as x:
            print("log:", x)
            return False

    async def decide(self, i, message_id, text, result):
        async with self.lock:
            msg = await i.channel.fetch_message(message_id)
            if not msg.components:
                return await i.followup.send("التقديم انتهى من قبل.", ephemeral=True)
            e = msg.embeds[0]
            uid = int(e.footer.text.split(":")[1])
            note = "وصلت الرسالة للعضو."
            try:
                member = i.guild.get_member(uid) or await i.guild.fetch_member(uid)
                await member.send(text)
            except discord.HTTPException:
                note = "⚠️ الرسالة ما وصلت (العضو قافل الخاص أو طلع من السيرفر)."
            e.add_field(name="النتيجة", value=f"{result} بواسطة {i.user.mention}", inline=False)
            await msg.edit(embed=e, view=None)
        await i.followup.send(note, ephemeral=True)
        await self.log("تقديم إدارة", f"<@{uid}>\n{result} بواسطة {i.user.mention}")

    async def open(self, i, key, answers=()):
        async with self.lock:
            g = i.guild
            old = discord.utils.find(lambda c: owner_id(c) == i.user.id, g.text_channels)
            if old:
                return await i.followup.send(R.HAS_TICKET.format(c=old.mention), ephemeral=True)
            cat = g.get_channel(TICKET_CATEGORY_ID)
            if not isinstance(cat, discord.CategoryChannel):
                return await i.followup.send("آيدي كاتيجوري التذاكر غير صحيح.", ephemeral=True)
            see = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                              read_message_history=True, attach_files=True)
            perms = {g.default_role: discord.PermissionOverwrite(view_channel=False),
                     i.user: see, g.me: see}
            if g.owner:
                perms[g.owner] = see
            roles = [r for rid in role_ids(key) if (r := g.get_role(rid))]
            for role in roles:
                perms[role] = see
            title = SECTIONS[key][0]
            num = next_number(cat)
            ch = await g.create_text_channel(f"🎫・{num}", category=cat, overwrites=perms,
                                             topic=f"owner:{i.user.id} type:{key}")
        card = discord.Embed(title=f"✦ YONAN FAMILY ・ {title} ✦", color=COLOR, description=(
            f"{R.TICKET_HELLO.format(u=i.user.mention)}\n──────────\n"
            f"🎫 رقم التذكرة: **{num}**\n👤 صاحب التذكرة: {i.user.mention}\n"
            f"🛡️ المستلم: في الانتظار"))
        for name, value in answers:
            if value:
                card.add_field(name=name, value=value, inline=False)
        # نفس صورة هوية السيرفر الموجودة في لوحة التذاكر
        pic, file = picture("panel")
        extra = {"file": file} if file else {}
        try:
            await ch.send(f"{i.user.mention} ✦ {' '.join(r.mention for r in roles)}",
                          embeds=[pic, card] if pic else [card], view=Controls(self),
                          allowed_mentions=discord.AllowedMentions(users=True, roles=True),
                          **extra)
        except discord.HTTPException:
            try:
                await ch.delete(reason="فشل إرسال لوحة التذكرة")
            except discord.HTTPException:
                pass
            raise
        msg = await i.followup.send(R.OPENED.format(c=ch.mention), ephemeral=True, wait=True)
        await self.log("فتح تذكرة", f"{i.user.mention}\nالقسم: {title}")
        await asyncio.sleep(5)
        try:
            await msg.delete()
        except discord.HTTPException:
            pass

    async def close(self, ch, by):
        if not info(ch) or ch.id in self.closing:
            return
        self.closing.add(ch.id)
        try:
            await asyncio.sleep(5)
            lines = []
            async for m in ch.history(limit=None, oldest_first=True):
                line = f"[{m.created_at:%Y-%m-%d %H:%M}] {m.author} ({m.author.id}): {m.content}"
                if m.attachments:
                    line += " | مرفقات: " + " ".join(a.url for a in m.attachments)
                for em in m.embeds:
                    line += " | Embed: " + " / ".join(x for x in (em.title, em.description) if x)
                    for f in em.fields:
                        line += f" / {f.name}: {f.value}"
                if m.stickers:
                    line += " | ملصقات: " + ", ".join(s.name for s in m.stickers)
                lines.append(line)
            data = "\n".join(lines).encode()
            uid = owner_id(ch)
            if not await self.log("قفل تذكرة",
                                  f"{ch.name}\nصاحبها: <@{uid}>\nقفلها: {by.mention}", data):
                return await ch.send(R.NO_TRANSCRIPT)
            hidden = load_hidden()
            was_hidden = hidden.pop(str(ch.id), None) is not None
            save_hidden(hidden)
            # التذكرة المخفية ما توصل نسختها لصاحبها
            member = None if was_hidden else ch.guild.get_member(uid)
            if member:
                try:
                    await member.send("نسخة من تذكرتك",
                                      file=discord.File(io.BytesIO(data), "ticket.txt"))
                except discord.HTTPException:
                    pass
            await ch.delete()
        finally:
            self.closing.discard(ch.id)

    # ----- الأوامر -----
    async def cog_check(self, ctx):
        # أوامر التذكرة تشتغل داخل التذاكر فقط
        return ctx.command.name in ("panel", "نقاطي") or info(ctx.channel) is not None

    async def staff_only(self, ctx):
        if is_staff(ctx.author, ctx.channel):
            return True
        await ctx.reply(R.NO_PERM)
        return False

    @commands.command(name="panel")
    @commands.has_permissions(administrator=True)
    async def panel(self, ctx):
        ch = ctx.guild.get_channel(TICKET_PANEL)
        if not ch:
            return await ctx.reply("آيدي روم لوحة التذاكر غير صحيح.")
        pic, file = picture("panel")
        if file:
            await ch.send(embed=pic, file=file, view=Panel(self))
        else:
            await ch.send(embed=discord.Embed(title="✦ YONAN FAMILY ・ التذاكر ✦", color=COLOR),
                          view=Panel(self))
        await ctx.message.add_reaction("✅")

    @commands.command(name="نقاطي", aliases=["points", "نقاط"])
    async def my_points(self, ctx):
        total = get_points(ctx.author.id)
        e = discord.Embed(title="🏆 نقاط الإدارة", color=COLOR,
                          description=f"👤 العضو: {ctx.author.mention}\n⭐ مجموع نقاطك: **{total}**")
        e.set_footer(text="YONAN FAMILY ・ نظام نقاط استلام التذاكر")
        await ctx.reply(embed=e, mention_author=False)

    @commands.command(name="delete")
    async def delete(self, ctx):
        if await self.staff_only(ctx):
            await ctx.send(R.CLOSING)
            await self.close(ctx.channel, ctx.author)

    @commands.command(name="name")
    async def rename(self, ctx, *, name):
        if await self.staff_only(ctx):
            await ctx.channel.edit(name=name[:90])
            await ctx.message.add_reaction("✅")

    async def member_of(self, ctx):
        if not await self.staff_only(ctx):
            return None
        m = next(iter(ctx.message.mentions), None)
        if ctx.message.reference and not re.search(r"<@!?\d+>", ctx.message.content):
            ref = await ctx.channel.fetch_message(ctx.message.reference.message_id)
            m = ctx.guild.get_member(ref.author.id)
        if not m:
            await ctx.reply(R.NO_MEMBER)
        return m

    @commands.command(name="add")
    async def add(self, ctx):
        if m := await self.member_of(ctx):
            await ctx.channel.set_permissions(m, view_channel=True, send_messages=True,
                                              read_message_history=True)
            await ctx.send(R.TICKET_ADDED.format(u=m.mention))

    @commands.command(name="remove")
    async def remove_member(self, ctx):
        m = await self.member_of(ctx)
        if m and m.id != owner_id(ctx.channel) and m != ctx.guild.me:
            await ctx.channel.set_permissions(m, overwrite=None)
            await ctx.send(R.TICKET_REMOVED.format(u=m.mention))

    @commands.command(name="call")
    async def call(self, ctx, *, text=""):
        if not await self.staff_only(ctx):
            return
        m = ctx.guild.get_member(owner_id(ctx.channel))
        if not m:
            return await ctx.reply(R.TICKET_OWNER_LEFT)
        msg = f"🔔 {text or R.CALL.format(u=m.mention)}\n{ctx.channel.mention}"
        try:
            await m.send(msg)
            await ctx.reply(R.CALL_SENT)
        except discord.Forbidden:
            await ctx.send(f"{m.mention} {msg}")

    @commands.command(name="help")
    async def help_reply(self, ctx):
        if (is_staff(ctx.author, ctx.channel)
                or any(r.id == STAFF_ROLE for r in ctx.author.roles)):
            await ctx.send(HELP_TEXT)
        else:
            await ctx.reply(R.NO_PERM)

    @commands.command(name="hide")
    async def hide(self, ctx):
        if not is_boss(ctx.author):
            return await ctx.reply(R.NO_PERM)
        ch, data = ctx.channel, load_hidden()
        if str(ch.id) in data:
            return await ctx.reply("التذكرة مخفية من قبل.")
        saved = []
        for target, ow in ch.overwrites.items():
            allow, deny = ow.pair()
            saved.append([target.id, isinstance(target, discord.Role), allow.value, deny.value])
        data[str(ch.id)] = saved
        save_hidden(data)
        await ch.edit(overwrites={
            ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                      read_message_history=True)})
        await ctx.message.add_reaction("✅")

    @commands.command(name="unhide")
    async def unhide(self, ctx):
        if not is_boss(ctx.author):
            return await ctx.reply(R.NO_PERM)
        ch, data = ctx.channel, load_hidden()
        if str(ch.id) not in data:
            return await ctx.reply("التذكرة مش مخفية.")
        perms = {}
        for tid, is_role, allow, deny in data[str(ch.id)]:
            target = ctx.guild.get_role(tid) if is_role else ctx.guild.get_member(tid)
            if target:
                perms[target] = discord.PermissionOverwrite.from_pair(
                    discord.Permissions(allow), discord.Permissions(deny))
        await ch.edit(overwrites=perms)
        data.pop(str(ch.id))
        save_hidden(data)
        await ctx.message.add_reaction("✅")

# ========= تشغيل البوت =========
class Bot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix=PREFIX, intents=intents, help_command=None)

    async def setup_hook(self):
        cog = Tickets(self)
        await self.add_cog(cog)
        self.add_view(Panel(cog))
        self.add_view(Controls(cog))
        self.add_view(ApplyDecide(cog))

    async def on_command_error(self, ctx, error):
        # بدون بريفكس كل رسالة تنحسب أمر، فنتجاهل الباقي
        if isinstance(error, (commands.CommandNotFound, commands.CheckFailure)):
            return
        print("error:", error)

if __name__ == "__main__":
    token = os.getenv("TOKEN")
    if not token:
        raise SystemExit("حط التوكن في متغير البيئة TOKEN")
    Bot().run(token)

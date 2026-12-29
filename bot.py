import asyncio, io, json, os, re, time, typing
import discord
from discord.ext import commands, tasks

# ========= الإعدادات =========
PREFIX = ""                 # بدون بريفكس: تكتب "حذف" مباشرة
COLOR = 0xD4AF37            # ذهبي مثل صور التكتات
STAFF_ROLE = 1585330836809457706    # رتبة الدعم الفني
TICKET_PANEL = 1585040203280818358  # روم لوحة التكت
LOG_CHANNEL = 1586812844752638092   # روم حفظ التكتات (الترانسكربت)
APPLY_CHANNEL = 1585417375598248026  # روم تقديم الإدارة (طلبات القبول والرفض)
HIDDEN_FILE = "hidden_tickets.json"
TICKET_CATEGORY_ID = 1586854085112504440  # كاتيجوري التذاكر (كل الأقسام)
APPLY_ROLE = 1497617804277579866    # رتبة تقديم الإدارة: تتمنشن وتقبل وترفض
NOTIFY_ROLE_SUPPORT = 1585473288954585128    # تتمنشن في تكت الدعم الفني
NOTIFY_ROLE_FEMALE = 1586338218796916867     # تتمنشن في تكت توثيق البنات
NOTIFY_ROLE_RANK = 1586325994430799952      # تتمنشن في تكت تقديم الإدارة
NOTIFY_ROLE_PERSON = 1585375842043826419     # تتمنشن في تكت الشكوى
NOTIFY_ROLE_BY_SECTION = {
    "support": NOTIFY_ROLE_SUPPORT,
    "female": NOTIFY_ROLE_FEMALE,
    "rank": NOTIFY_ROLE_RANK,
    "person": NOTIFY_ROLE_PERSON,
}
VERIFY_ROLE = 1585415062015705109    # رتبة التوثيق
COMPLAINT_ROLES = (1497835132898513036, 1495178435465707530, 1497581693266169916)  # رتب الشكوى
COUNTER_FILE = "tickets_data.json"
POINTS_FILE = "staff_points.json"
ACCEPTED_FILE = "accepted_applicants.json"
REJECTED_FILE = "rejected_applicants.json"
REAPPLY_DAYS = 3
CLAIM_PREFIX = " claimed:"
STREAM_NAME = "YONAN FAMILY"                      # النص اللي يظهر تحت اسم البوت
STREAM_URL = "https://www.twitch.tv/yonanfamily"   # لازم رابط Twitch أو YouTube حتى تظهر الحالة البنفسجية

# ========= الردود =========
class R:
    TICKET_FAIL = "صار خطأ وما انفتحت التذكرة."
    NO_PERM = "ما عندك صلاحية."
    CLOSING = "🔒 جاري قفل التذكرة..."
    HAS_TICKET = "عندك تذكرة مفتوحة: {c}"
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

PANEL_ORDER = ("rank", "support", "female", "person")
PANEL_DESC = {
    "rank": "تكت مخصصة للانضمام لطاقم الإدارة (فقط)",
    "support": "تكت مخصصة للاستفسارات والأسئلة",
    "female": "تكت مخصصة لتوثيق البنات (فويس)",
    "person": "تكت مخصصة لتقديم شكوى على شخص",
}
SECTION_ROLES = {
    "female": (VERIFY_ROLE,),
    "support": (STAFF_ROLE, NOTIFY_ROLE_SUPPORT),
    "person": (*COMPLAINT_ROLES, NOTIFY_ROLE_SUPPORT),
    "rank": (APPLY_ROLE, NOTIFY_ROLE_RANK),
}

HELP_TEXT = ("__تفضل معك الدعم الفني لعائلة يونان كيف نقدر نساعدك؟"
             "<a:pp341:816340976250650695>__")
ACCEPT_TEXT = (
    "*<a:823809824277266442:968074277922426910> مرحبا يا عضونا العزيز "
    "<a:823809824277266442:968074277922426910>*\n"
    "نشكرك على اهتمامك ورغبتك في الانضمام إلى الطاقم الإداري، وبعد مراجعة تقديمك وتقييمه، "
    "يسعدنا إعلامك بأنه تم قبول طلبك، وأهلاً بيك معانا في الإدارة <:emoji_40:962989838137700352>\n\n"
    "<a:812674845451092020:968074344007893002> *YONAN FAMILY* "
    "<a:812674845451092020:968074344007893002>"
)
REJECT_TEXT = (
    "### __<a:823809824277266442:968074277922426910> مرحبا يا عضونا العزيز "
    "<a:823809824277266442:968074277922426910>__\n"
    "نشكرك على اهتمامك ورغبتك في الانضمام إلى الطاقم الإداري، ولكن بعد مراجعة تقديمك وتقييمه، "
    "نعتذر منك، فقد تقرر عدم قبول طلبك في الوقت الحالي <:emoji_40:962989838137700352>\n\n"
    "### <a:812674845451092020:968074344007893002> __YONAN FAMILY__ "
    "<a:812674845451092020:968074344007893002>")
WAITING = "في الانتظار"
LED = "<a:lineled:1514163175719964773>"
EM_TITLE = "<:__:1474322713480003634>"
EM_HELLO = "<a:823809824277266442:968074277922426910>"
EM_HINT = "<:__:1474324466329718886>"
EM_L = "<a:emoji_181:1512762257627418806>"   # إيموجي القسم (قبل)
EM_R = "<a:emoji_180:1512762226249957377>"   # إيموجي القسم (بعد)
CLAIM_LINE = f"◈ {EM_L} المستلم {EM_R} ⟫ "
CLAIM_LINE_F = f"◈ {EM_L} المستلمة {EM_R} ⟫ "     # توثيق البنات
OWNER_LABEL = {"female": "صاحبة التذكرة"}
STATUS_OPEN = "◈ الحالة ⟫ مفتوحة"
STATUS_CLAIMED = "◈ الحالة ⟫ قيد المعالجة"
TOP_LINE = f"❖❖ {LED}{LED}  ❖ YONAN FAMILY ❖ {LED}{LED}  ❖ ❖"
BOTTOM_LINE = f"❖ {LED * 13}   ❖"
TICKET_HINTS = {
    "support": "اكتب طلبك بالتفصيل، وفريقنا سيتولى أمرك.",
    "person": "نأخذ شكواك بجدية، لو عندك دليل ابعته هنا، صور أو تسجيل.",
    "female": "استني وحدة من فريق التوثيق، وبتشرحلك الخطوات هنا.",
    "rank": "الإدارة بتتواصل معاك هنا، خليك قريب.",
}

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

def load_accepted():
    try:
        with open(ACCEPTED_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return set(str(x) for x in data) if isinstance(data, list) else set()
    except (FileNotFoundError, ValueError):
        return set()

def mark_accepted(user_id):
    accepted = load_accepted()
    accepted.add(str(user_id))
    tmp = ACCEPTED_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sorted(accepted), f, ensure_ascii=False, indent=2)
    os.replace(tmp, ACCEPTED_FILE)

def is_accepted(user_id):
    return str(user_id) in load_accepted()

def load_rejected():
    try:
        with open(REJECTED_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}

def mark_rejected(user_id):
    data = load_rejected()
    data[str(user_id)] = time.time()
    tmp = REJECTED_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, REJECTED_FILE)

def reapply_wait(user_id):
    """ثواني متبقية قبل ما يقدر يتقدم من جديد، أو 0 لو خلصت المهلة"""
    ts = load_rejected().get(str(user_id))
    if not ts:
        return 0
    left = REAPPLY_DAYS * 86400 - (time.time() - ts)
    return max(0, left)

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
        answers = [("الاسم", self.name.value), ("العمر", self.age.value),
                   ("البلد", self.country.value), ("السبب", self.why.value),
                   ("التواجد", self.time.value)]
        try:
            ticket = await self.cog.open(i, "rank", answers)
        except discord.HTTPException as x:
            print("ticket:", x)
            return await i.followup.send(R.TICKET_FAIL, ephemeral=True)
        if not ticket:
            return   # عنده تذكرة مفتوحة أصلًا، cog.open رد عليه بنفسه
        try:
            await ticket.send(
                "__**الرجاء الانتظار** حتى تتم مراجعة تقديمك من الإدارة "
                "<a:2366loadingpixel:1586843433903853769>__\n"
                f"__{i.user.mention}__",
                allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            pass
        review_ch = i.guild.get_channel(APPLY_CHANNEL)
        if not review_ch:
            print("apply: ما لقيت روم التقديمات، تأكد من APPLY_CHANNEL:", APPLY_CHANNEL)
            return
        e = discord.Embed(title="📋 تقديم إدارة جديد", color=COLOR,
                          description=f"من: {i.user.mention}\nالتذكرة: {ticket.mention}")
        for label, value in answers:
            e.add_field(name=label, value=value, inline=False)
        e.set_footer(text=f"id:{i.user.id}")
        try:
            pings = " ".join(f"<@&{r}>" for r in role_ids("rank"))
            await review_ch.send(content=f"{pings} تقديم إدارة جديد 📋", embed=e,
                                 view=ApplyDecide(self.cog),
                                 allowed_mentions=discord.AllowedMentions(roles=True))
        except discord.HTTPException as x:
            print("apply:", x)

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
        await i.response.defer(ephemeral=True)
        await self.cog.decide(i, i.message.id, ACCEPT_TEXT, "✅ تم القبول")

    @discord.ui.button(label="رفض", emoji="❌", style=discord.ButtonStyle.danger,
                       custom_id="apply:reject")
    async def reject(self, i, button):
        await i.response.defer(ephemeral=True)
        await self.cog.decide(i, i.message.id, REJECT_TEXT, "❌ تم الرفض")

class Panel(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        select = discord.ui.Select(
            custom_id="nova:open", placeholder="يرجى اختيار القسم المناسب",
            options=[discord.SelectOption(label=SECTIONS[k][0], value=k,
                                          emoji=SECTIONS[k][1], description=PANEL_DESC[k])
                     for k in PANEL_ORDER])

        async def chosen(i):
            key = select.values[0]
            if key == "rank":
                if not is_accepted(i.user.id):
                    wait = reapply_wait(i.user.id)
                    if wait:
                        d, h = int(wait // 86400), int(wait % 86400 // 3600)
                        await i.response.send_message(
                            f"رفض تقديمك من قبل، تقدر تعيد التقديم بعد {d} يوم و{h} ساعة.",
                            ephemeral=True)
                        return await i.message.edit(view=Panel(cog))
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
        self.menu = discord.ui.Select(
            custom_id="nova:menu", placeholder="⚙️ إدارة وأوامر التذكرة",
            options=[
                discord.SelectOption(label="أوامر التذكرة", value="options", emoji="⚙️",
                                     description="شرح كل أمر وكيف تكتبه"),
                discord.SelectOption(label="قفل التذكرة", value="close", emoji="🔒",
                                     description="حفظ نسخة وحذف التذكرة"),
            ])
        self.menu.callback = self.chosen
        self.add_item(self.menu)

    async def chosen(self, i):
        action = {"options": self.options, "close": self.close}
        await action[self.menu.values[0]](i)

    async def reset(self, i):
        # ترجع القائمة فاضية بعد كل اختيار
        try:
            await i.message.edit(view=Controls(self.cog))
        except discord.HTTPException:
            pass

    async def interaction_check(self, i):
        if is_staff(i.user, i.channel):
            return True
        await i.response.send_message(R.NO_PERM, ephemeral=True)
        await self.reset(i)
        return False

    async def options(self, i):
        R_ = "\u200f"   # يثبت الاتجاه من اليمين لليسار حتى ما يختلط السطر
        e = discord.Embed(title="⚙️ أوامر التذكرة", color=COLOR, description=(
            f"{R_}اكتب الأمر **هنا داخل التذكرة** وابعته كرسالة عادية.\n\n"
            f"{R_}**للإدارة المسؤولة عن التذكرة**\n"
            f"{R_}➕ تضيف عضو للتذكرة\n`اضافة @user`\n"
            f"{R_}➖ تطلع عضو منها\n`ازالة @user`\n"
            f"{R_}✏️ تغير اسم التذكرة\n`name new-name`\n"
            f"{R_}🔔 تنادي صاحب التذكرة، أو شخص معين وسبب\n`تعال @شخص السبب`\n"
            f"{R_}💬 ترحيب الدعم الفني، وتستلم التذكرة وتاخذ نقطة\n`تفضل`\n"
            f"{R_}🗑️ تحفظ نسخة وتحذف التذكرة\n`حذف` أو `قفل`"))
        e.set_footer(text="YONAN FAMILY ・ مكان user منشن الشخص نفسه")
        await i.response.send_message(embed=e, ephemeral=True)
        await self.reset(i)

    async def close(self, i):
        await i.response.send_message("متأكد تبي تقفل التذكرة؟",
                                      view=Confirm(self.cog), ephemeral=True)
        await self.reset(i)

# ========= نظام التذاكر =========
REMIND_AFTER = 3 * 3600   # ساعات السكوت قبل ما نذكّر صاحب التذكرة
CLOSE_AFTER = REMIND_AFTER + 2 * 3600   # + ساعتين إضافيتين قبل القفل التلقائي

class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot, self.lock, self.closing = bot, asyncio.Lock(), set()
        self.claims = {}
        self.last_activity = {}   # channel id -> آخر وقت كتب فيه صاحب التذكرة
        self.reminded = set()     # تذاكر اتذكّر صاحبها ولسه ما رد

    async def cog_load(self):
        self.watch_tickets.start()

    def cog_unload(self):
        self.watch_tickets.cancel()

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not info(message.channel):
            return
        if message.author.id == owner_id(message.channel):
            self.last_activity[message.channel.id] = time.time()
            self.reminded.discard(message.channel.id)

    @tasks.loop(minutes=5)
    async def watch_tickets(self):
        now = time.time()
        for cid, last in list(self.last_activity.items()):
            ch = self.bot.get_channel(cid)
            if not ch:
                self.last_activity.pop(cid, None)
                self.reminded.discard(cid)
                continue
            elapsed = now - last
            if cid not in self.reminded and elapsed >= REMIND_AFTER:
                uid = owner_id(ch)
                try:
                    await ch.send(
                        f"<@{uid}> ⏳ ما وصلنا رد منك من 3 ساعات، كمل كلامك، "
                        "وإلا التذكرة بتنقفل تلقائيًا خلال ساعتين.",
                        allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    pass
                self.reminded.add(cid)
            elif cid in self.reminded and elapsed >= CLOSE_AFTER:
                self.last_activity.pop(cid, None)
                self.reminded.discard(cid)
                try:
                    await self.close(ch, self.bot.user)
                except discord.HTTPException:
                    pass

    @watch_tickets.before_loop
    async def before_watch(self):
        await self.bot.wait_until_ready()

    async def claim_ticket(self, ch, user):
        """يستلم التذكرة للموظف. يرجع (True, نقاطه) أو (False, آيدي المستلم الحالي)"""
        async with self.lock:
            already = self.claims.get(ch.id) or claimed_by(ch)
            if already is not None:
                return False, already
            topic = ch.topic or ""
            await ch.edit(topic=f"{topic}{CLAIM_PREFIX}{user.id}")
            self.claims[ch.id] = user.id
            card_msg = None
            async for m in ch.history(limit=30, oldest_first=True):
                if (m.author.id == self.bot.user.id and m.embeds
                        and STATUS_OPEN in (m.embeds[-1].description or "")):
                    card_msg = m
                    break
            if card_msg:
                embeds = list(card_msg.embeds)
                card = embeds[-1]
                card.description = (card.description or "").replace(
                    f"{CLAIM_LINE}{WAITING}", f"{CLAIM_LINE}{user.mention}"
                ).replace(
                    f"{CLAIM_LINE_F}{WAITING}", f"{CLAIM_LINE_F}{user.mention}"
                ).replace(STATUS_OPEN, STATUS_CLAIMED)
                extra = {}
                if card.image.url:
                    # نعيد ربط الصورة بالـ Embed حتى لا تظهر مرتين بعد التعديل
                    name = card.image.url.split("?")[0].rsplit("/", 1)[-1]
                    _, file = picture(os.path.splitext(name)[0])
                    if file:
                        card.set_image(url=f"attachment://{file.filename}")
                        extra["attachments"] = [file]
                await card_msg.edit(embeds=embeds, **extra)
            return True, add_point(user.id)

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

    async def _auto_close_rejected(self, ch, delay=300):
        await asyncio.sleep(delay)
        if ch.id in self.closing:
            return
        self.closing.add(ch.id)
        self.last_activity.pop(ch.id, None)
        self.reminded.discard(ch.id)
        try:
            uid = owner_id(ch)
            await self.log("تقديم مرفوض ・ حذف تلقائي", f"{ch.name}\nصاحبها: <@{uid}>")
            await ch.delete()
        except discord.HTTPException:
            pass
        finally:
            self.closing.discard(ch.id)

    async def decide(self, i, message_id, text, result):
        async with self.lock:
            msg = await i.channel.fetch_message(message_id)
            if not msg.components:
                return await i.followup.send("التقديم انتهى من قبل.", ephemeral=True)
            e = msg.embeds[0]
            uid = int(e.footer.text.split(":")[1])
            target = discord.utils.find(
                lambda c: owner_id(c) == uid and info(c) and info(c)[2] == "rank",
                i.guild.text_channels)
            if target and result == "✅ تم القبول":
                try:
                    member = i.guild.get_member(uid) or await i.guild.fetch_member(uid)
                    await target.set_permissions(
                        member, overwrite=discord.PermissionOverwrite(
                            view_channel=True, send_messages=True,
                            read_message_history=True, attach_files=True))
                except (discord.HTTPException, discord.NotFound):
                    pass
            if target:
                note = "تم إرسال النتيجة في تذكرة التقديم."
                try:
                    await target.send(f"<@{uid}> {text}",
                                      allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    note = "⚠️ ما قدرت أرسل النتيجة داخل التذكرة."
                else:
                    if result != "✅ تم القبول":
                        asyncio.create_task(self._auto_close_rejected(target))
            else:
                note = "⚠️ ما لقيت تذكرة التقديم؛ تم إشعاره في روم التقديمات."
                apply_ch = i.guild.get_channel(APPLY_CHANNEL)
                if apply_ch:
                    try:
                        await apply_ch.send(f"<@{uid}> {text}",
                                            allowed_mentions=discord.AllowedMentions(users=True))
                    except discord.HTTPException:
                        pass
            if result == "✅ تم القبول":
                mark_accepted(uid)
            else:
                mark_rejected(uid)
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
            pending = key == "rank" and not is_accepted(i.user.id)
            applicant_perms = discord.PermissionOverwrite(
                view_channel=True, send_messages=False,
                read_message_history=True, attach_files=False) if pending else see
            perms = {g.default_role: discord.PermissionOverwrite(view_channel=False),
                     i.user: applicant_perms, g.me: see}
            if g.owner:
                perms[g.owner] = see
            roles = [r for rid in role_ids(key) if (r := g.get_role(rid))]
            for role in roles:
                perms[role] = see
            title = SECTIONS[key][0]
            num = next_number(cat)
            ch = await g.create_text_channel(f"🎫・{num}", category=cat, overwrites=perms,
                                             topic=f"owner:{i.user.id} type:{key}")
        female = key == "female"
        owner_label = OWNER_LABEL.get(key, "صاحب التذكرة")
        claim_line = CLAIM_LINE_F if female else CLAIM_LINE
        extra_lines = "".join(
            f"◈ {name} ⟫ {' '.join(str(value).split())}\n"
            for name, value in answers if value)
        if extra_lines:
            extra_lines = f"\n{extra_lines}"
        card = discord.Embed(
            color=COLOR, timestamp=discord.utils.utcnow(),
            description=(
                f"{TOP_LINE}\n"
                f"\u2003\u2003\u2003\u2003{title}{EM_TITLE}\n\n"
                f"أهلاً بك{EM_HELLO}  {i.user.mention}\n"
                f"{TICKET_HINTS[key]}{EM_HINT}\n\n"
                f"◈ رقم التذكرة ⟫ #{num}\n"
                f"◈ {EM_L} القسم {EM_R} ⟫ {title}\n"
                f"◈ {EM_L} {owner_label} {EM_R} ⟫ {i.user.mention}\n"
                f"{claim_line}{WAITING}\n"
                f"{STATUS_OPEN}\n"
                f"{extra_lines}\n"
                f"{BOTTOM_LINE}"))
        card.set_footer(text="YONAN FAMILY ・ نظام التذاكر")
        # دمج الصورة داخل نفس Embed التذكرة حتى لا تتكرر عند تعديلها وقت الاستلام
        image_key = {"support": "support", "person": "complaint", "female": "verification", "rank": "panel"}.get(key, "panel")
        pic, file = picture(image_key)
        if pic and file:
            card.set_image(url=f"attachment://{file.filename}")
        extra = {"file": file} if file else {}
        try:
            notify_id = NOTIFY_ROLE_BY_SECTION.get(key)
            mroles = [r for rid in ((notify_id,) if notify_id else role_ids(key))
                     if (r := g.get_role(rid))]
            await ch.send(f"{i.user.mention} ✦ {' '.join(r.mention for r in mroles)}",
                          embed=card, view=Controls(self),
                          allowed_mentions=discord.AllowedMentions(users=True, roles=True),
                          **extra)
            self.last_activity[ch.id] = time.time()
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
        return ch

    async def close(self, ch, by):
        if not info(ch) or ch.id in self.closing:
            return
        self.closing.add(ch.id)
        self.last_activity.pop(ch.id, None)
        self.reminded.discard(ch.id)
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
        return False   # صامت: العضو العادي ما يطلعله رد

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

    @commands.command(name="حذف", aliases=["قفل", "delete"])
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

    @commands.command(name="اضافة", aliases=["add", "اضف"])
    async def add(self, ctx):
        if m := await self.member_of(ctx):
            await ctx.channel.set_permissions(m, view_channel=True, send_messages=True,
                                              read_message_history=True)
            await ctx.send(R.TICKET_ADDED.format(u=m.mention))

    @commands.command(name="ازالة", aliases=["remove", "ازل"])
    async def remove_member(self, ctx):
        m = await self.member_of(ctx)
        if m and m.id != owner_id(ctx.channel) and m != ctx.guild.me:
            await ctx.channel.set_permissions(m, overwrite=None)
            await ctx.send(R.TICKET_REMOVED.format(u=m.mention))

    @commands.command(name="تعال", aliases=["نداء", "call", "come", "نادي"])
    async def call(self, ctx, member: typing.Optional[discord.Member] = None, *, text=""):
        if not await self.staff_only(ctx):
            return
        m = member or ctx.guild.get_member(owner_id(ctx.channel))
        if not m:
            return await ctx.reply(R.TICKET_OWNER_LEFT)
        reason = f"\n**السبب:** {text}" if text else ""
        await ctx.send(f"{m.mention} 🔔 {R.CALL.format(u=m.mention)}{reason}",
                       allowed_mentions=discord.AllowedMentions(users=True))
        msg = f"🔔 {text or R.CALL.format(u=m.mention)}\n{ctx.channel.mention}"
        try:
            await m.send(msg)
        except discord.Forbidden:
            pass

    @commands.command(name="تفضل", aliases=["مساعدة", "help"])
    async def help_reply(self, ctx):
        if (is_staff(ctx.author, ctx.channel)
                or any(r.id == STAFF_ROLE for r in ctx.author.roles)):
            await ctx.send(HELP_TEXT)
            if info(ctx.channel):
                try:
                    await self.claim_ticket(ctx.channel, ctx.author)
                except discord.HTTPException as x:
                    print("claim:", x)

# ========= تشغيل البوت =========
class Bot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(
            command_prefix=PREFIX, intents=intents, help_command=None,
            activity=discord.Streaming(name=STREAM_NAME, url=STREAM_URL))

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

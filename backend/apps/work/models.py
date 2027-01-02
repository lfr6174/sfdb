import re

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from simple_history.models import HistoricalRecords

from apps.core.models import TimeStampedModel

# --- Work: abstract creations and their relationships ---

# --- Enums ---


class Language(models.TextChoices):
    ZH_HANT = "zh-hant", "繁體中文"
    ZH_HANS = "zh-hans", "簡體中文"
    NAN = "nan", "台語"
    HAK = "hak", "客語"
    EN = "en", "英文"
    JA = "ja", "日文"
    OTHER = "other", "其他"


class WorkGenre(models.TextChoices):
    NOVEL = "novel", "小說"
    POEM = "poem", "詩"
    COMIC = "comic", "漫畫"


class WorkLength(models.TextChoices):
    LONG = "long", "長篇"
    SHORT = "short", "中短篇"


class WorkProvenance(models.TextChoices):
    ORIGINAL = "original", "原創"
    LICENSED = "licensed", "代理"


class EncodingLevel(models.TextChoices):
    MINIMAL = "minimal", "簡略著錄"
    SECONDARY = "secondary", "間接著錄"
    PARTIAL = "partial", "部分核校"
    FULL = "full", "完整核校"


class DatePrecision(models.TextChoices):
    YEAR = "year", "年"
    MONTH = "month", "月"
    DAY = "day", "日"


class RelationKind(models.TextChoices):
    # Directed
    BASED_ON = "based_on", "衍生 (主=衍生作, 受=原作)"
    CONTINUES = "continues", "接續 (主=續作, 受=前作)"
    HOMAGE = "homage", "致敬 (主=致敬作, 受=原作)"
    # Undirected
    RELATED = "related", "關聯 (無向，任填)"


# --- Models ---


def validate_not_future_year(value):
    """Ensure the year is not in the future."""
    current_year = timezone.now().year
    limit = current_year + 1
    if value > limit:
        raise ValidationError("年份不得超過 %(limit)s 年。", params={"limit": limit})


def validate_isbn(value):
    """Validate ISBN format (10 or 13 digits) to ensure data integrity."""
    cleaned = value.replace("-", "").replace(" ", "")
    # re.ASCII: full-width digits look the same but never match a search for the real ISBN.
    if cleaned and not re.fullmatch(r"\d{13}|\d{9}[\dXx]", cleaned, re.ASCII):
        raise ValidationError("ISBN 長度必須為 10 或 13 碼純數字（可含連字號）。")


class Cycle(TimeStampedModel):
    """A collection of stories with similar themes or figures"""

    title = models.CharField(
        max_length=300,
        verbose_name="作品系列名稱",
        help_text="作品所屬的系列名稱，例如「基地系列」、「瀚星系列」、「火星三部曲」。",
    )
    note = models.TextField(
        blank=True, verbose_name="備註", help_text="任何補充說明，例如系列別名或歷史沿革。可留空。"
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ["title"]
        verbose_name = "作品系列"
        verbose_name_plural = "作品系列"

    def __str__(self):
        return self.title


class Work(TimeStampedModel):
    """An abstract creation, independent of its specific format."""

    title = models.CharField(
        max_length=300,
        verbose_name="標題",
        help_text="作品最廣為人知的原文標題，例如 'Starship Troopers' 或「酔歩する男」。",
    )
    genre = models.CharField(max_length=20, choices=WorkGenre.choices, verbose_name="體裁", help_text="作品的主要形式")
    work_length = models.CharField(
        max_length=20,
        choices=WorkLength.choices,
        verbose_name="篇幅",
        help_text="長篇指單冊或多冊獨立成書的作品；中短篇則屬收錄於選集或期刊的作品。",
    )
    provenance = models.CharField(
        max_length=20,
        choices=WorkProvenance.choices,
        verbose_name="作品來源",
        help_text="「原創」指本土或與本土關係密切的作者創作（如陳浩基）；「代理」指從海外取得版權於本土出版的作品（如劉慈欣）。此欄位為主觀判斷。",
    )
    language = models.CharField(
        max_length=20,
        choices=Language.choices,
        default=Language.ZH_HANT,
        verbose_name="原始語言",
        help_text="作品最初發表時使用的語言。若作者採雙語發表，則各語系獨立登載。混用多語的作品以敘事主文的語言為準，混用情形可標記「混語書寫」概念標籤。",
    )
    ori_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="首度發表日期",
        help_text="作品最早公開發表的日期。只知道年份也可以填寫，會自動計算精確度。不確定可留空。",
    )
    ori_date_precision = models.CharField(
        max_length=10,
        choices=DatePrecision.choices,
        default=DatePrecision.YEAR,
        verbose_name="日期精確度",
    )
    description = models.TextField(
        blank=True, verbose_name="作品簡介", help_text="簡要介紹作品，例如 logline 或 synopsis。可留空"
    )
    encoding_level = models.CharField(
        max_length=20,
        choices=EncodingLevel.choices,
        default=EncodingLevel.MINIMAL,
        verbose_name="著錄等級",
        help_text=(
            "此筆資料的著錄依據與完整度。"
            "簡略著錄：只登錄作品名或發表年份等識別資訊，尚未填寫作者、書介與出版紀錄。"
            "間接著錄：考據網路等二手資料，補充作者、書介、出版紀錄及可由書介判讀的概念標籤。"
            "部分核校：已取得並讀畢作品，核對間接著錄資訊，但仍有欄位或關聯未填。"
            "完整核校：已取得並讀畢作品，補充出版紀錄、親撰故事梗概、添加概念詳述、紀錄作品關聯。"
        ),
    )
    note = models.TextField(
        blank=True,
        verbose_name="內部備註",
        help_text="編目或行政用途，僅後台可見，不會顯示在網站上。可留空。",
    )

    cycle = models.ForeignKey(
        Cycle,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="works",
        verbose_name="所屬系列",
        help_text="若此作品屬於某個系列，請在此選取。獨立作品可留空。",
    )
    cycle_order = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="系列中的順序",
        help_text="作品在系列中的正式編號或建議閱讀順序，例如第一冊填「1」。前傳或外傳可使用小數，例如「1.5」。可留空。",
    )
    # NOTE: Use Decimal to support ordering like 1.5 for prequels or spin-offs

    agents = models.ManyToManyField(
        "agent.Agent",
        through="WorkAgent",
        related_name="works",
        verbose_name="人物/組織",
        blank=True,
    )
    concepts = models.ManyToManyField(
        "concept.Concept", through="WorkConcept", related_name="works", verbose_name="相關概念"
    )
    publications = models.ManyToManyField(
        "Publication", through="Manifestation", related_name="works", verbose_name="收錄於哪些出版物"
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ["-ori_date", "title"]
        verbose_name = "作品"
        verbose_name_plural = "作品"

    def __str__(self):
        date_str = f" ({self.partial_date_str})" if self.partial_date_str else ""
        return f"{self.title}{date_str}"

    @property
    def year(self):
        return self.ori_date.year if self.ori_date else None

    @property
    def partial_date_str(self):
        if not self.ori_date:
            return ""
        if self.ori_date_precision == DatePrecision.DAY:
            return self.ori_date.strftime("%Y-%m-%d")
        if self.ori_date_precision == DatePrecision.MONTH:
            return self.ori_date.strftime("%Y-%m")
        return str(self.ori_date.year)

    def clean(self):
        super().clean()
        if self.cycle_order is not None and self.cycle_id is None:
            raise ValidationError({"cycle_order": "請先填寫所屬系列，再登記其順序。"})


class WorkRelation(models.Model):
    """
    Represents a relationship between works.
    - Directed: Have a distinct subject -> object direction.
    - Undirected: Normalized on `save()` (`subject_work_id < object_work_id`) to prevent mirror duplicates.
    """

    subject_work = models.ForeignKey(
        "Work",
        on_delete=models.CASCADE,
        related_name="rels_as_subject",
        verbose_name="主詞作品",
        help_text="發起關聯的作品。通常為續作或衍生作，例如同人誌。",
    )
    object_work = models.ForeignKey(
        "Work",
        on_delete=models.CASCADE,
        related_name="rels_as_object",
        verbose_name="受詞作品",
        help_text="被關聯的作品。通常為前作或原作，例如《科學怪人》之於〈潘渡娜〉。",
    )
    kind = models.CharField(
        max_length=20,
        choices=RelationKind.choices,
        verbose_name="關係",
        help_text="定義這兩個作品間的關係。若為無向關係（如「關聯」），存檔時系統會自動標準化，無需在意主受詞順序。",
    )
    note = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="備註",
        help_text="（選填）補充說明這段關係的細節，例如「致敬某某元素」、「參考某年某人訪談」等。",
    )

    class Meta:
        verbose_name = "作品關聯"
        verbose_name_plural = "作品關聯"
        constraints = [
            models.UniqueConstraint(fields=["subject_work", "object_work", "kind"], name="unique_work_relation"),
            models.CheckConstraint(
                condition=~Q(subject_work=F("object_work")), name="no_self_reference_work_relation"
            ),
        ]

    def __str__(self):
        return f"{self.subject_work} -> {self.object_work}"

    def save(self, *args, **kwargs):
        # If undirected relation, enforce subject_id < object_id to prevent mirror duplicates
        if self.kind == RelationKind.RELATED:
            s_id = self.subject_work_id or 0
            o_id = self.object_work_id or 0
            if s_id > o_id:
                self.subject_work_id, self.object_work_id = o_id, s_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        # save() swaps the two sides, which is after the unique check has run. Swapping here
        # instead would not work: the admin sets subject_work again before saving.
        if (
            self.kind == RelationKind.RELATED
            and WorkRelation.objects.filter(
                subject_work=self.object_work_id, object_work=self.subject_work_id, kind=self.kind
            )
            .exclude(pk=self.pk)
            .exists()
        ):
            raise ValidationError("這兩部作品已經有「關聯」，不用再加一次。")


class Role(models.Model):
    """
    Function provided by a contributor, e.g., author, illustrator, etc.
    https://id.loc.gov/ontologies/bibframe.html#Role
    """

    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="職責代號",
        help_text="僅供程式內部識別用，使用英文小寫與底線，例如：illustrator、cover_designer。不會對外顯示。",
    )
    verb = models.CharField(
        max_length=10,
        verbose_name="動詞形式",
        help_text="接在人名後面使用，例如填「繪」，顯示時會呈現為「王小明 繪」。",
    )
    noun = models.CharField(
        max_length=10,
        verbose_name="名詞",
        help_text="接在職稱標題後使用，例如填「繪師」，顯示時會呈現為「繪師：王小明」。",
    )
    description = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="說明",
        help_text="在填表時顯示的補充說明，幫助填表者區分相近職責，例如「僅限小說封面插圖，漫畫作畫請用『畫』」。可留空。",
    )
    order = models.PositiveIntegerField(
        default=0, verbose_name="顯示順序", help_text="數字越小越靠前，用來控制下拉選單中的排列順序。"
    )

    class Meta:
        verbose_name = "職責"
        verbose_name_plural = "職責"
        ordering = ["order", "code"]

    def __str__(self):
        if self.description:
            return f"{self.noun}　{self.description}"
        return self.noun


class WorkAgent(models.Model):
    """
    Agent and its role (i.e. contribution) in relation to the work.
    https://id.loc.gov/ontologies/bibframe.html#Contribution
    """

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="contributions", verbose_name="作品")
    agent = models.ForeignKey(
        "agent.Agent",
        on_delete=models.CASCADE,
        related_name="work_contributions",
        verbose_name="人物/組織",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="work_agents",
        verbose_name="擔任的職責",
        help_text="人物或組織在此作品中的職責，例如「作者」、「繪師」。",
    )
    order = models.PositiveSmallIntegerField(
        default=0,
        verbose_name="顯示順序",
        help_text="同一職責有多人時，數字小的排前面。不同職責之間的排序由職責類型本身控制。",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["work", "agent", "role"], name="unique_work_agent_role")]
        ordering = ["order"]
        verbose_name = "作品創作者"
        verbose_name_plural = "作品創作者"

    def __str__(self):
        return f"{self.agent.name} ({self.role.noun})"


class WorkConcept(models.Model):
    """How a specific concept is applied in a work."""

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="work_concepts", verbose_name="作品")
    concept = models.ForeignKey(
        "concept.Concept",
        on_delete=models.CASCADE,
        related_name="work_concepts",
        verbose_name="概念",
    )
    description = models.CharField(
        max_length=300,
        blank=True,
        verbose_name="在此作品中的應用方式",
        help_text="說明這個概念在作品中如何呈現，例如「時間旅行：以冬眠技術度過兩千年時光」。可留空。",
    )
    order = models.PositiveSmallIntegerField(default=0, verbose_name="顯示順序")

    history = HistoricalRecords()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["work", "concept"], name="unique_work_concept")]
        ordering = ["order"]
        verbose_name = "作品相關概念"
        verbose_name_plural = "作品相關概念"

    def __str__(self):
        return f"{self.concept.name}"


class Manifestation(models.Model):
    """Physical embodiment of an expression of a work, mapping Works to Publications."""

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="manifestations", verbose_name="作品")
    publication = models.ForeignKey(
        "Publication", on_delete=models.CASCADE, related_name="manifestations", verbose_name="收錄於此出版品"
    )
    name = models.CharField(
        max_length=300,
        blank=True,
        verbose_name="在此出版品中的篇名",
        help_text="作品在這本出版品中使用了不同的篇名時填寫，例如同一篇短篇在不同選集中有不同譯名。作品與出版品名稱相同可留空。",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["work", "publication"], name="unique_manifestation")]
        verbose_name = "收錄紀錄"
        verbose_name_plural = "收錄紀錄"

    def __str__(self):
        return f"{self.work.title} ⊆ {self.publication.title}"


class ManifestationAgent(models.Model):
    """
    Agent and its role (i.e. contribution) in relation to the Manifestation,
    such as a translator for a short story in an anthology.
    """

    manifestation = models.ForeignKey(
        Manifestation,
        on_delete=models.CASCADE,
        related_name="contributions",
        verbose_name="收錄紀錄",
        help_text="此人物/組織對應的收錄紀錄（作品 × 出版品）。",
    )
    agent = models.ForeignKey(
        "agent.Agent", on_delete=models.CASCADE, related_name="manifestation_contributions", verbose_name="人物/組織"
    )
    display_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="顯示名稱",
        help_text="若人物/組織在此篇使用了特定筆名或譯名時填寫，否則留空。",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="manifestation_agents",
        verbose_name="擔任的職責",
        help_text="通常是譯者，用以紀錄同一選集的作品有多名譯者的狀況。",
    )
    order = models.PositiveSmallIntegerField(
        default=0, verbose_name="顯示順序", help_text="同一職責有多人時，數字小的排前面。"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["manifestation", "agent", "role"], name="unique_manifestation_agent_role")
        ]
        ordering = ["order"]
        verbose_name = "收錄作品的參與者"
        verbose_name_plural = "收錄作品的參與者"

    def __str__(self):
        name_to_display = self.display_name or self.agent.name
        return f"{name_to_display} ({self.role.noun})"


# --- Publication: physical/digital releases and their contributors ---

# --- Enums ---


class PublicationSource(models.TextChoices):
    BOOK = "book", "書籍"
    MAGAZINE = "magazine", "雜誌"
    NEWSPAPER = "newspaper", "報紙"
    WEBSITE = "website", "網站"
    OTHER = "other", "其它"


class PublicationMediaType(models.TextChoices):
    PRINT = "print", "紙本"
    DIGITAL = "digital", "電子"
    AUDIO = "audio", "有聲"


class BindingType(models.TextChoices):
    HARDCOVER = "hardcover", "精裝"
    PAPERBACK = "paperback", "平裝"
    SOFTCOVER = "softcover", "軟精裝"
    SADDLE = "saddle", "騎馬釘"


# --- Models ---


class Series(TimeStampedModel):
    """A collection of publications, like a book series or magazine"""

    title = models.CharField(max_length=300, verbose_name="叢書名稱")
    publisher = models.ForeignKey(
        "agent.Agent",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="published_series",
        verbose_name="出版商",
        help_text="發行此叢書的人物/組織，不確定可留空。",
    )
    note = models.TextField(blank=True, verbose_name="備註")
    history = HistoricalRecords()

    class Meta:
        ordering = ["title"]
        verbose_name = "叢書"
        verbose_name_plural = "叢書"

    def __str__(self):
        if self.publisher_id:
            return f"{self.title}（{self.publisher.name}）"
        return self.title


class Publication(TimeStampedModel):
    """
    Resource reflecting an individual, material embodiment of a Work.
    https://id.loc.gov/ontologies/bibframe.html#Instance
    """

    publisher = models.ForeignKey(
        "agent.Agent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_publications",
        verbose_name="出版商",
        help_text="負責出版此作品的人物/組織，通常是商業出版社。不確定可留空。",
    )
    title = models.CharField(
        max_length=300, verbose_name="出版品名稱", help_text="書籍填書名，雜誌填期刊名稱，網站填網站名稱。"
    )
    subtitle = models.CharField(
        max_length=300,
        blank=True,
        verbose_name="副標題",
        help_text="例如《第五號屠宰場》的「兒童十字軍」；也能填寫雜誌名稱未包含的期號資訊。可留空。",
    )
    series = models.ManyToManyField(
        Series,
        through="SeriesPublication",
        related_name="publications",
        blank=True,
        verbose_name="所屬叢書/刊物",
        help_text="出版品可隸屬於特定書系、叢書、類書等無序集合，或是期刊、報紙與雜誌等有序集合。",
    )
    language = models.CharField(
        max_length=20,
        choices=Language.choices,
        default=Language.ZH_HANT,
        verbose_name="出版語言",
        help_text="此出版品使用的語言，通常是讀者實際閱讀的語言。混用多語時以主文語言為準，混用情形寫在備註。",
    )
    source = models.CharField(max_length=20, choices=PublicationSource.choices, verbose_name="出版形式")
    media = models.CharField(
        max_length=20,
        choices=PublicationMediaType.choices,
        default=PublicationMediaType.PRINT,
        verbose_name="出版媒介",
    )
    binding = models.CharField(
        max_length=20,
        choices=BindingType.choices,
        blank=True,
        verbose_name="裝訂",
        help_text="僅適用於紙本出版品，非紙本留空。",
    )
    pub_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="出版日期",
        help_text="此出版品正式發行的日期。只知道年份也可以填寫，會自動計算精確度。可留空",
    )
    pub_date_precision = models.CharField(
        max_length=10,
        choices=DatePrecision.choices,
        default=DatePrecision.YEAR,
        verbose_name="日期精確度",
    )
    isbn = models.CharField(
        max_length=50,
        blank=True,
        validators=[validate_isbn],
        verbose_name="ISBN",
        help_text="書籍的 ISBN 編號，不含連字號。非書籍或不知道可留空。",
    )
    edition_statement = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="版本說明",
        help_text="說明此版本的特殊之處，例如「限量親簽版」、「修訂新版新增後記」、「此版有刪節」等。可留空。",
    )
    note = models.TextField(
        blank=True,
        verbose_name="內部備註",
        help_text="編目或行政用途，僅後台可見，不會顯示在網站上。可留空。",
    )

    agents = models.ManyToManyField(
        "agent.Agent",
        through="PublicationAgent",
        related_name="publications",
        verbose_name="人物/組織",
        blank=True,
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ["pub_date", "title"]
        verbose_name = "出版品"
        verbose_name_plural = "出版品"

    def __str__(self):
        media_str = f"[{self.composite_media_display}]"
        date_str = f"({self.partial_date_str})" if self.partial_date_str else ""
        return f"{self.title}{media_str}{date_str}"

    @property
    def year(self):
        return self.pub_date.year if self.pub_date else None

    @property
    def partial_date_str(self):
        if not self.pub_date:
            return ""
        if self.pub_date_precision == DatePrecision.DAY:
            return self.pub_date.strftime("%Y-%m-%d")
        if self.pub_date_precision == DatePrecision.MONTH:
            return self.pub_date.strftime("%Y-%m")
        return str(self.pub_date.year)

    @property
    def composite_media_display(self):
        mapping = {
            ("book", "print"): "紙本書",
            ("book", "digital"): "電子書",
            ("book", "audio"): "有聲書",
            ("magazine", "print"): "雜誌",
            ("magazine", "digital"): "電子雜誌",
            ("newspaper", "print"): "報紙",
            ("newspaper", "digital"): "電子報",
            ("website", "digital"): "網站",
            ("website", None): "網站",
        }
        return mapping.get((self.source, self.media), self.get_source_display())

    def clean(self):
        super().clean()
        if self.source == PublicationSource.WEBSITE and self.media != PublicationMediaType.DIGITAL:
            raise ValidationError({"media": "網站的出版媒介只能設定為「電子」。"})
        if self.binding and self.media != PublicationMediaType.PRINT:
            raise ValidationError({"binding": "裝訂方式僅適用於紙本出版品。"})

    def save(self, *args, **kwargs):
        if self.source == PublicationSource.WEBSITE:
            self.media = PublicationMediaType.DIGITAL
        if self.media != PublicationMediaType.PRINT:
            self.binding = ""
        if self.isbn:
            self.isbn = self.isbn.replace("-", "").replace(" ", "").upper()
        super().save(*args, **kwargs)


class SeriesPublication(models.Model):
    """Membership of a publication in a series, with the series' own coding."""

    series = models.ForeignKey(
        Series, on_delete=models.CASCADE, related_name="series_publications", verbose_name="叢書/刊物"
    )
    publication = models.ForeignKey(
        Publication, on_delete=models.CASCADE, related_name="series_publications", verbose_name="出版品"
    )
    code = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="叢書編號",
        help_text="出版品在此叢書內的編號，例如「7」「E010」「第 245 期」，可留空。",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["series", "publication"], name="unique_series_publication")]
        ordering = ["series__title"]
        verbose_name = "叢書收錄"
        verbose_name_plural = "叢書收錄"

    def __str__(self):
        return f"{self.series.title} - {self.publication.title}"

    def clean(self):
        super().clean()
        if not self.series_id or not self.publication_id:
            return
        series_publisher_id = self.series.publisher_id
        pub_publisher_id = self.publication.publisher_id
        if series_publisher_id and pub_publisher_id and series_publisher_id != pub_publisher_id:
            raise ValidationError("此叢書的出版商與出版品的出版商不一致，請確認是否選錯叢書。")


class PublicationAgent(models.Model):
    """
    Agent and its role (i.e. contribution) in relation to the publication.
    https://id.loc.gov/ontologies/bibframe.html#Contribution
    """

    publication = models.ForeignKey(
        Publication, on_delete=models.CASCADE, related_name="contributions", verbose_name="出版品"
    )
    agent = models.ForeignKey(
        "agent.Agent",
        on_delete=models.CASCADE,
        related_name="publication_contributions",
        verbose_name="人物/組織",
    )
    display_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="顯示名稱",
        help_text="若此人物/組織在這本出版品中使用了特定筆名或譯名，請填寫；否則留空，系統會自動使用登錄的本名。",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="publication_agents",
        verbose_name="職責",
        help_text="人物/組織在此出版品中的職責，例如「編輯」和「繪師」。",
    )
    order = models.PositiveSmallIntegerField(
        default=0, verbose_name="顯示順序", help_text="同一職責有多人時，數字小的排前面。"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["publication", "agent", "role"], name="unique_publication_agent_role")
        ]
        ordering = ["order"]
        verbose_name = "出版品參與者"
        verbose_name_plural = "出版品參與者"

    def __str__(self):
        name_to_display = self.display_name or self.agent.name
        return f"{name_to_display} ({self.role.noun})"


# --- Catalogue: awards and reading lists ---

# --- Enums ---


class CatalogueType(models.TextChoices):
    AWARD = "award", "獎項"
    READING_LIST = "reading_list", "書單"


# --- Models ---


class Catalogue(TimeStampedModel):
    """
    A literary award or reading list as a *persistent* entity (not a single year's running).
    Individual yearly results live on WorkCatalogue.year, so one award is a single row here.
    """

    title = models.CharField(
        max_length=300,
        unique=True,
        verbose_name="名稱",
        help_text="獎項或書單的正式名稱，例如「星雲獎」、「紐約時報書單」。不分年度，歷年共用同一筆。",
    )
    catalogue_type = models.CharField(
        max_length=20,
        choices=CatalogueType.choices,
        verbose_name="類型",
        help_text="「獎項」用於有評選與得獎結果的文學獎；「書單」用於推薦清單、必讀書目等。",
    )
    about = models.TextField(
        blank=True,
        verbose_name="簡介",
        help_text="說明這個獎項或書單的背景、評選標準、來源，以及歷年沿革或制度變遷。可留空。",
    )
    history = HistoricalRecords()

    class Meta:
        verbose_name = "精選"
        verbose_name_plural = "精選"
        ordering = ["title"]

    def __str__(self):
        return self.title


class Category(models.Model):
    """A division within a catalogue (e.g. 短篇小說組). Scoped to one catalogue, reused across years."""

    catalogue = models.ForeignKey(
        Catalogue, on_delete=models.CASCADE, related_name="categories", verbose_name="所屬獎項/書單"
    )
    name = models.CharField(
        max_length=100,
        verbose_name="組別名稱",
        help_text="獎項的組別或書單的分組，例如「短篇小說組」、「新詩組」、「必讀」。",
    )
    order = models.PositiveSmallIntegerField(
        default=0, verbose_name="顯示順序", help_text="數字越小越靠前，用來控制下拉選單中的排列順序。"
    )

    class Meta:
        verbose_name = "組別"
        verbose_name_plural = "組別"
        ordering = ["order", "name"]
        constraints = [models.UniqueConstraint(fields=["catalogue", "name"], name="unique_catalogue_category")]

    def __str__(self):
        return f"{self.catalogue.title}：{self.name}"


class WorkCatalogue(TimeStampedModel):
    catalogue = models.ForeignKey(
        Catalogue, on_delete=models.CASCADE, related_name="work_catalogues", verbose_name="獎項/書單"
    )
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="work_catalogues", verbose_name="作品")
    year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[validate_not_future_year],
        verbose_name="屆次/年份",
        help_text="此筆收錄所屬的年份。可用來篩選歷年結果；不分年度的書單可留空。",
    )
    category = models.ForeignKey(
        Category,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="work_catalogues",
        verbose_name="組別",
        help_text="此作品入選的組別，必須屬於同一個獎項/書單。無分組可留空。",
    )
    result = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="結果",
        help_text="獎別或評價，自由填寫，例如「首獎」、「佳作」、「優選」、「入選」、「五星」、「必讀」。可留空。",
    )
    note = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="備註",
        help_text="補充說明，例如「共同得獎」、「特別提及」等特殊情況。可留空。",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["catalogue", "work", "year", "category"], name="unique_work_catalogue")
        ]
        ordering = ["-year"]
        verbose_name = "獎項與書單收錄紀錄"
        verbose_name_plural = "獎項與書單收錄紀錄"

    def __str__(self):
        year_str = f" {self.year}" if self.year else ""
        result_str = f"（{self.result}）" if self.result else ""
        return f"{self.catalogue.title}{year_str}：{self.work.title}{result_str}"

    def clean(self):
        super().clean()
        if self.category_id and self.catalogue_id and self.category.catalogue_id != self.catalogue_id:
            raise ValidationError({"category": "所選組別必須屬於同一個獎項/書單。"})

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, ValidationInfo, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.features.base import Feature, FeatureConfig
from app.features.captcha import (
    CAPTCHA_METHOD_KEYS,
    CAPTCHA_METHODS,
    DEFAULT_CAPTCHA_METHOD,
)
from app.features.generation import GENERATION_HINTS

WaitUntil = Literal["domcontentloaded", "load", "networkidle"]
SelectorValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SelectorCandidates = list[SelectorValue]
TextValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TextCandidates = list[TextValue]
SELECTOR_HINT = "按顺序尝试，第一个命中的选择器生效"


class FlowOpenConfig(FeatureConfig):
    url: str = Field(
        default="{base_url}",
        min_length=1,
        description="要打开的地址，支持 {base_url} 占位符",
        json_schema_extra={"ui:widget": "text"},
    )
    wait_until: WaitUntil = Field(
        default="domcontentloaded",
        description="页面加载完成的判定条件",
        json_schema_extra={"ui:widget": "select"},
    )
    retry_count: int = Field(
        default=5,
        ge=0,
        le=20,
        description="首次访问失败后的重试次数；网络错误或站点错误页均重试，错误页重试时临时禁用当前标签页缓存；0 表示不重试",
    )


class AuthFormLoginConfig(FeatureConfig):
    username_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='username']"],
        min_length=1,
        description=f"用户名输入框选择器；{SELECTOR_HINT}",
    )
    password_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='password']"],
        min_length=1,
        description=f"密码输入框选择器；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button[type='submit']"],
        min_length=1,
        description=f"登录按钮选择器；{SELECTOR_HINT}",
    )
    username_field: str = Field(default="username", description="表单用户名字段名")
    password_field: str = Field(default="password", description="表单密码字段名")
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description="登录后可见的成功元素；检查主页面及可见同源 iframe，所有祖先 iframe 须可见且同源；同一选择器任一匹配可见即通过；留空仅提交，不证明登录成功",
    )
    success_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=120,
        strict=True,
        description="提交后等待可见登录成功元素的秒数；步骤总超时须覆盖凭据获取、填写、提交及此等待，不会自动延长步骤超时或重新提交",
    )


class AuthPasswordVerifyConfig(FeatureConfig):
    password_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='password']"],
        min_length=1,
        description=f"账户密码输入框选择器；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button[type='submit']"],
        min_length=1,
        description=f"密码验证提交按钮选择器；{SELECTOR_HINT}",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"验证成功后出现的元素，可选；留空仅提交，不证明验证成功；{SELECTOR_HINT}",
    )


class AuthTotpLoginConfig(FeatureConfig):
    code_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='code']"],
        min_length=1,
        description=f"动态验证码输入框选择器；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"可选提交按钮选择器；留空只填写，交由后续登录步骤提交；{SELECTOR_HINT}",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list, description=f"验证成功后出现的元素；{SELECTOR_HINT}"
    )
    service_hint: str = Field(
        default="",
        description="所有 2FA 提供商必须填写的服务匹配名称",
    )
    username_hint: str = Field(default="", description="可选的 2FA 账户用户名，用于区分同一服务的账户")
    totp_provider_id: str = Field(default="builtin.twofauth", pattern=r"^(builtin\.twofauth|plugin\.[a-z][a-z0-9-]{0,62})$")

    @model_validator(mode="after")
    def _validate_provider(self):
        if not self.service_hint.strip():
            raise PydanticCustomError(
                "totp_service_hint_required", "Value error, service_hint is required for every 2FA provider",
            )
        return self


class ChallengeTurnstileConfig(FeatureConfig):
    wait_seconds: int = Field(
        default=15,
        ge=1,
        le=120,
        description=(
            "从步骤开始计算的 Turnstile 总等待上限；"
            "包含 DOM 检测、CFbox 识别和点击后的等待"
        ),
    )


class ChallengeAltchaConfig(FeatureConfig):
    widget_selector: SelectorCandidates = Field(
        default_factory=lambda: ["altcha-widget"],
        min_length=1,
        description=f"ALTCHA 组件选择器；{SELECTOR_HINT}",
    )
    checkbox_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            "altcha-widget .altcha-checkbox-wrap label",
            "altcha-widget .altcha-checkbox input[type='checkbox']",
        ],
        min_length=1,
        description=f"ALTCHA 验证复选框或标签选择器；{SELECTOR_HINT}",
    )
    token_selector: SelectorCandidates = Field(
        default_factory=lambda: ["altcha-widget input[name='altchaPayload']"],
        min_length=1,
        description=f"ALTCHA 验证通过后写入 Token 的隐藏输入框；{SELECTOR_HINT}",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"额外成功元素选择器，可选；{SELECTOR_HINT}",
    )
    wait_seconds: int = Field(
        default=30,
        ge=1,
        le=120,
        description="等待 ALTCHA 验证通过的最长秒数",
    )


class ChallengeSliderConfig(FeatureConfig):
    container_selector: SelectorCandidates = Field(
        default_factory=lambda: ["#nc_1_wrapper"],
        min_length=1,
        description=f"滑块容器选择器；{SELECTOR_HINT}",
    )
    handle_selector: SelectorCandidates = Field(
        default_factory=lambda: ["#nc_1_n1z"],
        min_length=1,
        description=f"滑块手柄选择器；{SELECTOR_HINT}",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list, description=f"验证成功后出现的元素；{SELECTOR_HINT}"
    )


CaptchaCharset = Literal[
    "alnum",
    "digits",
    "lower",
    "upper",
    "letters",
    "digits_lower",
    "digits_upper",
    "any",
]


class ImageCaptchaFieldsConfig(FeatureConfig):
    captcha_method: str = Field(
        default=DEFAULT_CAPTCHA_METHOD,
        description=(
            "图形验证码识别方式；可选值来自系统内置的识别方法，"
            "新方法加入后会自动出现在下拉选项中"
        ),
        json_schema_extra={
            "enum": list(CAPTCHA_METHOD_KEYS),
            "enum_titles": {method.key: method.label for method in CAPTCHA_METHODS},
            "enum_descriptions": {
                method.key: method.description for method in CAPTCHA_METHODS
            },
        },
    )
    image_selector: SelectorCandidates = Field(
        default_factory=lambda: ["img.captcha"],
        min_length=1,
        description=f"验证码图片选择器；{SELECTOR_HINT}",
    )
    input_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='captcha']"],
        min_length=1,
        description=f"验证码输入框选择器；{SELECTOR_HINT}",
    )
    refresh_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"刷新验证码的按钮或图片选择器；留空则尝试点击验证码图片；{SELECTOR_HINT}",
    )
    min_confidence: float = Field(
        default=0.95,
        ge=0,
        le=1,
        description="ddddocr 最低置信度；低于该值时刷新验证码，无法刷新则重新开始任务",
    )
    charset: CaptchaCharset = Field(
        default="alnum",
        description="识别结果必须符合的字符集；不符合时按低置信度处理",
        json_schema_extra={
            "enum_titles": {
                "alnum": "数字 + 大小写字母",
                "digits": "纯数字",
                "lower": "纯小写字母",
                "upper": "纯大写字母",
                "letters": "大小写字母",
                "digits_lower": "数字 + 小写字母",
                "digits_upper": "数字 + 大写字母",
                "any": "不限制",
            }
        },
    )
    length: int = Field(
        default=0,
        ge=0,
        le=20,
        description="期望字符数；0 表示不校验长度",
    )

    @field_validator("captcha_method")
    @classmethod
    def _validate_captcha_method(cls, value: str) -> str:
        from app.features.plugin_registry import plugin_captcha_method_keys

        keys = [*CAPTCHA_METHOD_KEYS, *sorted(plugin_captcha_method_keys())]
        if value not in keys:
            raise ValueError(f"未知的验证码识别方式: {value}；可选值: {', '.join(keys)}")
        return value


class ChallengeImageCaptchaConfig(ImageCaptchaFieldsConfig):
    submit_selector: SelectorCandidates = Field(
        default_factory=list, description=f"验证码提交按钮选择器；{SELECTOR_HINT}"
    )


class ChallengeGridCaptchaConfig(FeatureConfig):
    image_selector: SelectorCandidates = Field(
        default_factory=lambda: [".geetest_panel_box", ".geetest_widget"],
        min_length=1,
        description=f"验证码截图区域，必须同时包含目标参考图和完整九宫格；{SELECTOR_HINT}",
    )
    cell_selector: SelectorCandidates = Field(
        default_factory=lambda: [".geetest_item"],
        min_length=1,
        description=f"九宫格单元选择器，按从左到右、从上到下编号 1-9；{SELECTOR_HINT}",
    )
    selected_selector: str = Field(
        default='.geetest_selected, .selected, [aria-checked="true"], [aria-selected="true"]',
        description="对每个单元自身执行 CSS matches 判断是否已选中，不查找子元素",
    )
    refresh_selector: SelectorCandidates = Field(
        default_factory=lambda: [".geetest_refresh"],
        description=f"目标或匹配不清楚时刷新验证码的按钮；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=lambda: [".geetest_commit"],
        description=f"完成多选后提交验证码的按钮；{SELECTOR_HINT}",
    )
    max_refresh: int = Field(
        default=3, ge=0, le=10,
        description="识别不清刷新、验证失败换题及题目变化共用的额外重试次数；默认 3 次（最多 4 轮），0 表示不重试；未确认新题时不重复提交",
    )
    success_signals: TextCandidates = Field(
        default_factory=lambda: ["验证成功", "驗證成功", "今天已经签到过啦", "今天已經簽到過啦"],
        description="提交后页面出现的成功文本；任一命中即成功（不区分大小写）",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description="提交成功后出现的元素；任一命中即成功",
    )
    success_when_missing: SelectorCandidates = Field(
        default_factory=list,
        description="显式配置的成功后消失元素；全部消失才命中此条件；默认不以验证码消失判定成功",
    )
    success_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=120,
        description="等待成功条件的最长秒数；未配置任何成功条件或无法确认时返回 unknown",
    )


class SignButtonConfig(FeatureConfig):
    button_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button[type='submit']"],
        min_length=1,
        description=f"签到按钮选择器；{SELECTOR_HINT}",
    )
    confirm_selector: SelectorCandidates = Field(
        default_factory=list, description=f"二次确认按钮选择器；{SELECTOR_HINT}"
    )
    success_signals: list[str] = Field(default_factory=list, description="签到成功页面信号")


class FlowJumpConfig(FeatureConfig):
    match_mode: Literal["page", "always"] = Field(
        default="page",
        title="跳转匹配方式",
        description="page 需要页面文字或选择器匹配；always 无需页面匹配，仅由步骤 condition 控制",
        json_schema_extra={
            "enum_titles": {
                "page": "匹配页面文字或选择器",
                "always": "仅由步骤条件控制",
            }
        },
    )
    texts: TextCandidates = Field(
        default_factory=list,
        description="页面文字包含任意一项时命中；不区分大小写",
    )
    selectors: SelectorCandidates = Field(
        default_factory=list,
        description=f"页面存在任意一个选择器时命中；{SELECTOR_HINT}",
    )
    action: Literal["jump", "restart"] = Field(
        default="jump",
        description="命中后跳转到指定步骤，或重新开始整个任务",
        json_schema_extra={
            "enum_titles": {
                "jump": "跳转到指定步骤",
                "restart": "重新开始任务",
            }
        },
    )
    target_step_key: str = Field(
        default="",
        max_length=64,
        description="跳转目标步骤；动作=跳转到指定步骤时必填",
        json_schema_extra={"ui:widget": "step-key"},
    )
    max_jumps: int = Field(
        default=10,
        ge=0,
        le=100,
        description="本次任务最多跳转次数；防止条件持续命中导致死循环",
    )

    @model_validator(mode="after")
    def _validate_jump(self) -> "FlowJumpConfig":
        self.target_step_key = self.target_step_key.strip()
        if self.match_mode == "page" and not self.texts and not self.selectors:
            raise PydanticCustomError(
                "flow_jump_evidence_required", "Value error, 至少需要配置一项页面文字或选择器",
            )
        if self.action == "jump" and not self.target_step_key:
            raise PydanticCustomError(
                "flow_jump_target_required", "Value error, 跳转到指定步骤时需要填写目标步骤 key",
            )
        if self.target_step_key and ":" in self.target_step_key:
            raise PydanticCustomError(
                "flow_jump_target_invalid", "Value error, 目标步骤 key 不能包含冒号",
            )
        return self


class SignIframeImageCaptchaConfig(ImageCaptchaFieldsConfig):
    iframe_selector: SelectorCandidates = Field(
        default_factory=lambda: ["iframe"],
        min_length=1,
        description=f"签到表单 iframe 选择器；{SELECTOR_HINT}",
    )
    image_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            "img[alt*='CAPTCHA']",
            "img[src*='regimage']",
            "img[src*='image.php']",
            "img[src*='captcha']",
            "img.captcha",
        ],
        min_length=1,
        description=f"iframe 内验证码图片选择器；{SELECTOR_HINT}",
    )
    input_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[name='imagestring']", "input[name='captcha']"],
        min_length=1,
        description=f"iframe 内验证码输入框选择器；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button[id='ok']", "button[type='submit']"],
        min_length=1,
        description=f"iframe 内提交按钮选择器；{SELECTOR_HINT}",
    )
    fields: dict[str, str] = Field(default_factory=dict, description="iframe 内需要填写的静态字段")


class SignImageQuizConfig(FeatureConfig):
    image_selector: SelectorCandidates = Field(
        default_factory=lambda: ["img[src*='image.php']", "img[alt='captcha']"],
        min_length=1,
        description=f"答题图片选择器；{SELECTOR_HINT}",
    )
    answer_selector: SelectorCandidates = Field(
        default_factory=lambda: ["input[type='submit'][name^='captcha_']"],
        min_length=1,
        description=f"答题选项选择器；按页面顺序读取文本并点击命中项；{SELECTOR_HINT}",
    )
    question_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"题目文字选择器，可选；留空时只根据图片和选项作答；{SELECTOR_HINT}",
    )
    message_selector: SelectorCandidates = Field(
        default_factory=lambda: ["textarea[name='message']"],
        description=f"留言输入框选择器，可选；{SELECTOR_HINT}",
    )
    message_text: str = Field(
        default="每天长知识！",
        max_length=500,
        description="提交答题前填写的留言；留空则不填写",
    )
    refresh_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            "a[onclick*='reload_adbc2']",
            "a[onclick*='reload']",
        ],
        description=f"刷新答题图片或题目的选择器；模型无法确定答案时点击；{SELECTOR_HINT}",
    )
    submit_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"答题提交按钮选择器，可选；留空时点击选项本身提交；{SELECTOR_HINT}",
    )
    success_signals: list[str] = Field(
        default_factory=list,
        description="答题提交成功后页面出现的文本；任一命中即成功（不区分大小写）",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"答题提交成功后出现的元素；任一命中即成功；{SELECTOR_HINT}",
    )
    success_when_missing: SelectorCandidates = Field(
        default_factory=list,
        description=f"答题提交成功后消失的元素；任一消失即成功；{SELECTOR_HINT}",
    )
    success_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        description="等待答题成功条件的最长秒数",
    )
    max_refresh: int = Field(
        default=3,
        ge=0,
        le=10,
        description="视觉模型无法确定答案时最多刷新题目次数",
    )


class SignUnit3dClaimConfig(FeatureConfig):
    claim_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button[data-action='claim']"],
        description=f"UNIT3D Claim 按钮选择器；{SELECTOR_HINT}",
    )
    success_signals: list[str] = Field(
        default_factory=list,
        description="领取成功后页面出现的文本；任一命中即成功（不区分大小写）",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        description=f"领取成功后出现的元素；任一命中即成功；{SELECTOR_HINT}",
    )
    success_when_missing: SelectorCandidates = Field(
        default_factory=list,
        description=f"领取成功后消失的元素；任一消失即成功；{SELECTOR_HINT}",
    )
    success_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        description="等待成功条件的最长秒数",
    )


class ActionNavigateConfig(FeatureConfig):
    url: str = Field(
        default="{base_url}",
        min_length=1,
        description="目标地址，支持 {base_url} 占位符",
    )
    wait_until: WaitUntil = Field(default="domcontentloaded", description="页面加载完成条件")
    retry_count: int = Field(
        default=0,
        ge=0,
        le=20,
        description="连接关闭、重置、中止或网络超时后的额外重试次数；默认不重试。仅对确认可重复访问的页面启用，带签到、购买等副作用的 URL 请保持 0",
    )


class ActionClickConfig(FeatureConfig):
    selector: SelectorCandidates = Field(
        min_length=1, description=f"点击目标选择器；{SELECTOR_HINT}"
    )
    button: Literal["left", "right", "middle"] = Field(default="left", description="鼠标按键")
    click_count: int = Field(default=1, ge=1, le=3, description="点击次数")


class ActionFillConfig(FeatureConfig):
    selector: SelectorCandidates = Field(
        min_length=1, description=f"输入框选择器；{SELECTOR_HINT}"
    )
    value: str = Field(default="", description="要填入的值")
    clear: bool = Field(default=True, description="填写前是否清空")


class ActionWaitConfig(FeatureConfig):
    mode: Literal["duration", "appearance"] = Field(
        default="duration",
        title="等待方式",
        json_schema_extra={"enum_titles": {"duration": "固定时长", "appearance": "等待页面内容出现"}},
    )
    seconds: int = Field(default=2, ge=1, le=300, description="等待秒数")
    target_selector: SelectorCandidates = Field(
        default_factory=list, max_length=30, title="等待元素",
        description="当前页面上任一选择器匹配到可见元素即通过。",
    )
    target_text: TextCandidates = Field(
        default_factory=list, max_length=30, title="等待文案",
        description="当前页面正文包含任一文案即通过，不区分大小写。",
    )

    @model_validator(mode="after")
    def _validate_targets(self):
        if self.mode == "appearance" and not (self.target_selector or self.target_text):
            raise ValueError("等待页面内容出现时，至少填写一个元素选择器或一条文案")
        return self


class FlowResultConfig(FeatureConfig):
    output_value: bool = Field(
        default=True,
        description="写入步骤结果和站点任务结果的布尔值",
        json_schema_extra={
            "ui:widget": "switch-floating",
            "ui:trueLabel": "输出成功",
            "ui:falseLabel": "输出失败",
        },
    )
    message: str = Field(
        default="",
        max_length=2000,
        description="写入步骤结果和站点任务结果的信息；留空时使用输出值",
    )
    llm_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "启用本步骤的大模型结果判断；还需启用全局大模型判断开关。"
            "模型直接返回正文 JSON，须符合固定 JSON schema："
            "result (boolean) 和 reason (string)。system 约束 JSON schema；"
            "不声明或接受工具调用，正文 JSON 无效时步骤失败"
        ),
    )
    llm_prompt: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = Field(
        default="",
        description=(
            "可选的本步骤业务判断提示词；留空时使用全局提示词，也可继承模板提示词；"
            "需同时启用全局和本步骤大模型判断。仅填写业务判断规则，无需手写输出格式；"
            "worker 在运行时添加不可被业务提示词覆盖的 system 输出约束，不合并保存。"
            '模型直接返回正文 JSON，示例：'
            '{"result":true,"reason":"可见依据"}。'
            "reason 保存到步骤 data 并记录日志，可能包含页面隐私；系统要求不输出账号、密码、"
            "Cookie、验证码、令牌等敏感信息，已知密钥脱敏不等于完整 DLP 防护"
        ),
    )


class PurchaseClick(FeatureConfig):
    scope: Literal["product", "page"] = Field(
        default="product",
        title="点击范围",
        description="在当前商品内或整个页面中查找点击目标",
        json_schema_extra={"enum_titles": {"product": "商品内", "page": "整个页面"}},
    )
    selectors: SelectorCandidates = Field(
        min_length=1,
        max_length=20,
        title="点击选择器候选",
        description=SELECTOR_HINT,
    )


class PostBuyCardConfig(FeatureConfig):
    shop_url: str = Field(
        default="{base_url}/mybonus.php",
        min_length=1,
        description="补签卡商店地址，支持 {base_url} 占位符",
    )
    card_title: TextCandidates = Field(
        default_factory=lambda: ["购买补签卡"],
        min_length=1,
        description="商店中补签卡商品的标题候选，按顺序匹配",
    )
    purchase_quantity: int = Field(
        default=0,
        ge=0,
        le=365,
        title="购买数量",
        description=(
            "0 表示按待补签天数减去已有卡数自动补齐（不小于 0）；"
            "正数表示固定购买 N 张，即使没有待补签日期也购买"
        ),
    )
    layout: Literal["table", "grid", "custom"] = Field(
        default="table",
        title="商品布局",
        description=(
            "选择商品布局；网格卡片和自定义布局必须提供价格选择器，"
            "自定义布局还必须提供商品选择器"
        ),
        json_schema_extra={
            "enum_titles": {"table": "表格", "grid": "网格卡片", "custom": "自定义"},
        },
    )
    product_selectors: SelectorCandidates = Field(
        default_factory=list,
        title="商品选择器候选",
        description=(
            "留空时表格使用 table tr，网格卡片依次使用 "
            "form.magic-card、section article、article；"
            f"自定义布局必须显式配置；{SELECTOR_HINT}"
        ),
    )
    title_selectors: SelectorCandidates = Field(
        default_factory=lambda: ["h1", "h2", "h3", ".magic-card-header", ".card-title"],
        title="商品标题选择器候选",
        description=f"在商品内查找标题；{SELECTOR_HINT}",
    )
    price_selectors: SelectorCandidates = Field(
        default_factory=list,
        title="价格选择器候选",
        description=(
            "在商品内查找单张价格；留空时仅表格布局使用价格表格列索引；"
            f"网格卡片和自定义布局必须显式配置，不自动猜测价格；{SELECTOR_HINT}"
        ),
    )
    price_column_index: int = Field(
        default=2, ge=0, le=10, description="表格布局未配置价格选择器时使用的价格列索引"
    )
    price_regex: str = Field(
        default=r"([+-]?[0-9][0-9,]*(?:\.[0-9]+)?)",
        title="价格正则",
        description="商品单张价格正则，第一个分组为数值",
    )
    points_selectors: SelectorCandidates = Field(
        default_factory=list,
        title="魔力值选择器候选",
        description=f"读取魔力值的元素；留空使用 body；{SELECTOR_HINT}",
    )
    points_regex: str = Field(
        default=r"魔力值[^\d+\-]*([+-]?\d[\d,]*(?:\.\d+)?)",
        description="页面魔力值正则，第一个分组为数值",
    )
    card_count_selectors: SelectorCandidates = Field(
        default_factory=list,
        title="补签卡数量选择器候选",
        description=f"读取已有补签卡数量的元素；留空使用 body；{SELECTOR_HINT}",
    )
    card_count_regex: str = Field(
        default=r"[补補][签簽]卡[:：]\s*(\d+)",
        description="页面补签卡数量正则，第一个分组为数量",
    )
    card_count_url: str = Field(
        default="",
        title="补签卡库存地址",
        description="独立读取已有补签卡数量的地址，支持 {base_url} 占位符；留空在当前页面读取",
    )
    verification_timeout_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        title="购买验证等待秒数",
        description="首次读取、轮次间读取补签卡库存及每轮购买后核验的最长等待秒数",
    )
    quantity_selectors: SelectorCandidates = Field(
        default_factory=list,
        max_length=20,
        title="购买数量输入框候选",
        description=(
            "在当前唯一商品内查找购买数量输入框；留空逐张购买；"
            "配置后按目标剩余数量、余额及输入框 min/max/step 限制批量填写；"
            f"价格始终为单张价格；{SELECTOR_HINT}"
        ),
    )
    purchase_clicks: list[PurchaseClick] = Field(
        default=[{
            "scope": "product",
            "selectors": ["input[type='submit']", "button[type='submit']"],
        }],
        validate_default=True,
        min_length=1,
        max_length=10,
        title="购买点击项",
        description="按配置顺序执行点击；支持增删点击项，每项按顺序尝试选择器候选",
        json_schema_extra={"ui:widget": "purchase-clicks"},
    )
    option_selector: str = Field(
        default='input[name="option"]',
        description="已废弃，忽略此字段；仅保留历史配置",
        json_schema_extra={"ui:hidden": True},
    )
    exchange_action: str = Field(
        default="exchange",
        description="已废弃，忽略此字段；仅保留历史配置",
        json_schema_extra={"ui:hidden": True},
    )
    submit_value: str = Field(
        default="交换",
        description="已废弃，忽略此字段；仅保留历史配置",
        json_schema_extra={"ui:hidden": True},
    )
    max_price: int | None = Field(default=None, ge=1, description="单张补签卡最高价格")
    purchase_interval_seconds: int = Field(
        default=12, ge=0, le=120, description="两次购买之间的间隔秒数"
    )

    @field_validator("card_title", mode="before")
    @classmethod
    def _normalize_card_title(cls, value: object) -> object:
        if isinstance(value, str):
            return [value]
        return value

    @model_validator(mode="after")
    def _validate_layout(self) -> "PostBuyCardConfig":
        if self.layout == "custom" and not self.product_selectors:
            raise PydanticCustomError(
                "buy_card_product_selectors_required",
                "Value error, 自定义布局必须提供商品选择器 product_selectors",
            )
        if self.layout != "table" and not self.price_selectors:
            raise PydanticCustomError(
                "buy_card_price_selectors_required",
                "Value error, 网格卡片和自定义布局必须提供价格选择器 price_selectors",
            )
        return self


class PostResignConfig(FeatureConfig):
    attendance_url: str = Field(
        default="{base_url}/attendance.php",
        min_length=1,
        description="签到/日历页地址，支持 {base_url} 占位符",
    )
    card_count_regex: str = Field(
        default=r"[补補][签簽]卡[:：]\s*(\d+)",
        description="页面补签卡数量正则，第一个分组为数量",
    )
    calendar_title_selector: str = Field(
        default=".fc-toolbar-title", description="FullCalendar 月份标题选择器"
    )
    calendar_prev_selector: str = Field(
        default=".fc-prev-button", description="FullCalendar 上一月按钮选择器"
    )
    calendar_next_selector: str = Field(
        default=".fc-next-button", description="FullCalendar 下一月按钮选择器"
    )
    calendar_day_selector: str = Field(
        default=".fc-daygrid-day", description="FullCalendar 日期单元格选择器"
    )
    calendar_day_number_selector: str = Field(
        default=".fc-daygrid-day-number", description="日期数字元素选择器"
    )
    calendar_event_selector: str = Field(
        default=".fc-daygrid-event-harness a", description="日期内签到事件选择器"
    )
    calendar_block_selector: str = Field(
        default=".fc-daygrid-block-event", description="已签到事件 class"
    )
    calendar_dot_selector: str = Field(
        default=".fc-daygrid-dot-event", description="漏签事件 class"
    )
    ajax_path: str = Field(default="ajax.php", description="补签 AJAX 请求地址")
    ajax_action: str = Field(default="attendanceRetroactive", description="补签 action 参数")
    ajax_date_param: str = Field(default="params[date]", description="补签日期参数名")


class PostResignLoopConfig(FeatureConfig):
    max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        title="最大重试次数",
        description="页面循环补签未完成时的额外重试次数；默认首次提交后最多额外重试 3 次，需站点保证重复补签不重复扣卡",
    )
    attendance_url: str = Field(
        default="{base_url}/calendar",
        min_length=1,
        title="签到页地址",
        description="页面循环补签的日历地址，支持 {base_url} 占位符；仅处理 pending 中的过去日期",
    )
    calendar_title_selector: SelectorCandidates = Field(
        default_factory=lambda: [".cal-board > .cal-water"],
        min_length=1,
        max_length=20,
        title="日历标题选择器",
        description=(
            "日历月份标题必须唯一匹配；_month_label 只解析数字年月，不支持英文月份或自定义正则；"
            f"Playwright 选择器模板仅支持 {{date}}/{{day}}/{{month}}/{{year}}，不支持普通 CSS 花括号；{SELECTOR_HINT}"
        ),
    )
    calendar_prev_selector: SelectorCandidates = Field(
        default_factory=lambda: ['.cal-arr[aria-label="上一月"]'],
        min_length=1,
        max_length=20,
        title="上一月选择器",
        description=f"上一月按钮必须唯一匹配；仅支持日期占位符的 Playwright 选择器模板；{SELECTOR_HINT}",
    )
    calendar_next_selector: SelectorCandidates = Field(
        default_factory=lambda: ['.cal-arr[aria-label="下一月"]'],
        min_length=1,
        max_length=20,
        title="下一月选择器",
        description=f"下一月按钮必须唯一匹配；仅支持日期占位符的 Playwright 选择器模板；{SELECTOR_HINT}",
    )
    calendar_day_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            '.cal-grid > button.cal-cell:not(.mute):has(.cal-num:text-is("{day}"))',
        ],
        min_length=1,
        max_length=20,
        title="日历日期选择器",
        description=(
            "目标日期单元格必须唯一匹配，按当月筛选并排除相邻月；"
            f"每个 Playwright 选择器模板必须包含 {{date}} 或 {{day}}，也支持 {{month}}/{{year}}；{SELECTOR_HINT}"
        ),
    )
    calendar_selected_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            '.cal-grid > button.cal-cell.on:not(.mute):has(.cal-num:text-is("{day}"))',
        ],
        min_length=1,
        max_length=20,
        title="目标日期选中选择器",
        description=(
            "选中状态必须绑定目标日期并唯一匹配，按当月筛选并排除相邻月；"
            f"每个 Playwright 选择器模板必须包含 {{date}} 或 {{day}}，也支持 {{month}}/{{year}}；{SELECTOR_HINT}"
        ),
    )
    done_selector: SelectorCandidates = Field(
        default_factory=lambda: [
            '.cal-grid > button.cal-cell:not(.mute):has(.cal-num:text-is("{day}")) .cal-badge.att',
        ],
        min_length=1,
        max_length=20,
        title="目标日期已签到选择器",
        description=(
            "已签到标记必须绑定目标日期并唯一匹配，不能用其他日期的标记判定成功；"
            "按当月筛选并排除相邻月；"
            f"每个 Playwright 选择器模板必须包含 {{date}} 或 {{day}}，也支持 {{month}}/{{year}}；{SELECTOR_HINT}"
        ),
    )
    button_selector: SelectorCandidates = Field(
        default_factory=lambda: [".cal-att button.cal-att-pill.act"],
        min_length=1,
        max_length=20,
        title="按钮选择器",
        description=(
            "提交按钮必须唯一匹配，按钮文字必须包含“补签”，不能点击普通签到按钮；"
            f"仅支持日期占位符的 Playwright 选择器模板；{SELECTOR_HINT}"
        ),
    )
    wait_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        title="等待秒数",
        description="页面与按钮就绪等待上限；点击后立即交给后续步骤，循环回到本步骤时读取目标日期 done 标记确认完成",
    )
    max_month_jumps: int = Field(
        default=12,
        ge=0,
        le=120,
        title="最大翻月次数",
        description="定位目标年月时最多翻月次数；0 表示不翻月，仅处理当前月份",
    )

    @field_validator(
        "calendar_title_selector", "calendar_prev_selector", "calendar_next_selector",
        "calendar_day_selector", "calendar_selected_selector", "done_selector",
        "button_selector",
    )
    @classmethod
    def _validate_selector_templates(
        cls, value: SelectorCandidates, info: ValidationInfo,
    ) -> SelectorCandidates:
        for selector in value:
            literal = re.sub(r"\{(?:date|day|month|year)\}", "", selector)
            if "{" in literal or "}" in literal:
                raise PydanticCustomError(
                    "resign_selector_template_invalid",
                    "Value error, Playwright 选择器模板仅支持 {date}/{day}/{month}/{year}，不支持其他花括号语法",
                )
            if info.field_name in {
                "calendar_day_selector", "calendar_selected_selector", "done_selector",
            } and not any(token in selector for token in ("{date}", "{day}")):
                raise PydanticCustomError(
                    "resign_selector_date_required", "Value error, 每个目标日期选择器模板必须包含 {date} 或 {day}",
                )
        return value


class PostResignDialogConfig(FeatureConfig):
    entry_selector: SelectorCandidates = Field(
        default_factory=lambda: ['.attendance-card header button[title*="补签卡"]'],
        min_length=1,
        max_length=20,
        title="补签弹窗入口选择器",
        description=f"点击仅打开弹窗，不消费补签卡；不是日期模板；{SELECTOR_HINT}",
    )
    dialog_selector: SelectorCandidates = Field(
        default_factory=lambda: ['[role="dialog"][aria-label^="补签"]'],
        min_length=1,
        max_length=20,
        title="补签弹窗选择器",
        description=f"定位唯一可见且明确就绪的补签弹窗；不是日期模板；{SELECTOR_HINT}",
    )
    dialog_ready_selector: SelectorCandidates = Field(
        default_factory=list,
        max_length=20,
        title="弹窗内容就绪选择器",
        description=(
            "可选，相对唯一弹窗内的明确加载完成或合法空列表证据，须唯一可见命中；"
            "missing_button_as_signed 开启且无目标按钮时，须至少观察过一个可解析日期按钮，"
            "或此选择器唯一可见命中；两者皆无则 waiting_human，不视为已签到；"
            f"不是日期模板；{SELECTOR_HINT}"
        ),
    )
    button_selector: SelectorCandidates = Field(
        default_factory=lambda: ["button"],
        min_length=1,
        max_length=20,
        title="按钮选择器",
        description=(
            "相对唯一弹窗枚举可见且启用的日期按钮，点击日期按钮直接消费补签卡，无独立提交；"
            f"不是日期模板；{SELECTOR_HINT}"
        ),
    )
    date_regex: str = Field(
        default=r"(?<!\d)(?P<month>\d{2})-(?P<day>\d{2})(?!\d)",
        title="按钮日期正则",
        description=(
            "命名组 month/day，可另含 year；或命名组 date 捕获 ISO 日期。含 year 时必须同时含 month/day；"
            "未含 year 时按 pending 日期对应月日推导，多个年份有同一月日时禁止猜测；"
            "文本含明确 ISO 完整日期时不得忽略年份截取月日；"
            "命名 date 或完整 year/month/day 与 DOM 完整日期矛盾时拒绝；"
            "实际日期及 ISO 格式由 runner 校验，不是选择器模板"
        ),
    )
    missing_button_as_signed: bool = Field(
        default=False,
        strict=True,
        title="找不到日期按钮视为已签到",
        description=(
            "仅在唯一弹窗明确就绪后，目标日期按钮缺失时可视为已签到；"
            "须至少观察过一个可解析日期按钮，或 dialog_ready_selector 唯一可见命中，"
            "两者皆无则 waiting_human；"
            "默认关闭；不用于历史 unknown 自动消除，也不能将弹窗未加载视为已签到"
        ),
    )
    dialog_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        strict=True,
        title="弹窗等待秒数",
        description="点击入口后等待唯一弹窗明确就绪的最长秒数",
    )
    success_wait_seconds: int = Field(
        default=10,
        ge=1,
        le=60,
        strict=True,
        title="成功等待秒数",
        description="点击日期后捕获 done 或本次新出现成功提示，并等待刷新后稳定库存恰好减少 1 的最长秒数",
    )
    success_selector: SelectorCandidates = Field(
        default_factory=list,
        max_length=20,
        title="成功元素选择器",
        description=(
            "页面成功提示元素，与 success_regex 配合，仅接受本次新出现提示；"
            "baseline 在 prepare ACK + authorize 之后、实际点击之前采集；"
            "提示可瞬时出现后刷新，runner 捕获后等待稳定库存；与 done_selector 至少配置一项；"
            f"不是日期模板；{SELECTOR_HINT}"
        ),
    )
    success_regex: str = Field(
        default="补签成功",
        title="成功提示正则",
        description="匹配本次新出现的成功提示文本；提示本身不足以证明成功，还必须确认卡数恰好减少 1",
    )
    done_selector: SelectorCandidates = Field(
        default_factory=lambda: ['.attendance-calendar__day.is-done[title^="{date}"]'],
        max_length=20,
        title="目标日期已签到选择器",
        description=(
            "可选的目标日期完成标记，每项必须包含 {date} 或 {day}，也支持 {year}/{month}；"
            "必须绑定目标日期，不能使用其他日期标记；与 success_selector 至少配置一项；"
            f"确认完成仍需卡数恰好减少 1；{SELECTOR_HINT}"
        ),
    )
    card_count_selector: SelectorCandidates = Field(
        default_factory=lambda: ['.attendance-card header button[title*="补签卡"]'],
        min_length=1,
        max_length=20,
        title="补签卡数量选择器",
        description=f"必需的库存读取元素，提交前后核对卡数恰好减少 1；不是日期模板；{SELECTOR_HINT}",
    )
    card_count_regex: str = Field(
        default=r"补签\s*[×x]\s*(\d+)",
        title="补签卡数量正则",
        description="读取库存文本，第一个捕获组为卡数；必须包含捕获组，不是选择器模板",
    )

    @field_validator("date_regex", "success_regex", "card_count_regex")
    @classmethod
    def _validate_regex(cls, value: str, info: ValidationInfo) -> str:
        try:
            pattern = re.compile(value)
        except re.error as exc:
            raise ValueError("正则表达式无法编译") from exc
        if info.field_name == "date_regex":
            groups = pattern.groupindex
            month_day = {"month", "day"}.issubset(groups)
            if ("year" in groups and not month_day) or ("date" not in groups and not month_day):
                raise ValueError("日期正则必须含 month/day 或 date 命名组；含 year 时 month/day 都必需")
        if info.field_name == "card_count_regex" and not pattern.groups:
            raise ValueError("卡数正则必须包含捕获组")
        return value

    @field_validator("done_selector")
    @classmethod
    def _validate_done_templates(cls, value: SelectorCandidates) -> SelectorCandidates:
        for selector in value:
            literal = re.sub(r"\{(?:date|day|month|year)\}", "", selector)
            if "{" in literal or "}" in literal:
                raise ValueError("选择器模板仅支持 {date}/{day}/{month}/{year}")
            if not any(token in selector for token in ("{date}", "{day}")):
                raise ValueError("每个目标日期选择器模板必须包含 {date} 或 {day}")
        return value

    @model_validator(mode="after")
    def _validate_success_evidence(self) -> "PostResignDialogConfig":
        if not self.done_selector and not self.success_selector:
            raise ValueError("至少需要配置 done_selector 或 success_selector")
        return self


def _feature(
    key: str,
    name: str,
    category: str,
    cardinality: str,
    config_model: type[FeatureConfig],
    *,
    requires: tuple[str, ...] = (),
    description: str = "",
) -> Feature:
    return Feature(
        key=key,
        name=name,
        category=category,  # type: ignore[arg-type]
        cardinality=cardinality,  # type: ignore[arg-type]
        requires=frozenset(requires),  # type: ignore[arg-type]
        config_model=config_model,
        description=description,
        generation_hints=GENERATION_HINTS.get(key),
    )


FEATURE_LIST: tuple[Feature, ...] = (
    _feature(
        "flow.open",
        "打开站点",
        "flow",
        "single",
        FlowOpenConfig,
        description="打开站点首页或指定入口页。",
    ),
    _feature(
        "auth.form_login",
        "表单登录",
        "auth",
        "single",
        AuthFormLoginConfig,
        description="使用站点用户名和密码登录。",
    ),
    _feature(
        "auth.password_verify",
        "密码验证",
        "auth",
        "multiple",
        AuthPasswordVerifyConfig,
        description="仅填写站点账户密码并点击提交按钮；成功条件留空仅提交，不证明验证成功。",
    ),
    _feature(
        "challenge.2fa",
        "两步验证",
        "challenge",
        "multiple",
        AuthTotpLoginConfig,
        requires=("totp",),
        description="从 2FAuth 获取动态验证码完成二次验证。",
    ),
    _feature(
        "challenge.turnstile",
        "Turnstile 验证",
        "challenge",
        "multiple",
        ChallengeTurnstileConfig,
        requires=("cfbox",),
        description="处理 Cloudflare Turnstile 或类似的人机验证；通过 CFbox 识别截图复选框位置。",
    ),
    _feature(
        "challenge.altcha",
        "ALTCHA 验证",
        "challenge",
        "multiple",
        ChallengeAltchaConfig,
        description="定位并点击 ALTCHA 验证复选框，等待组件完成验证。",
    ),
    _feature(
        "challenge.slider",
        "滑块验证",
        "challenge",
        "multiple",
        ChallengeSliderConfig,
        description="拖动滑块完成验证。",
    ),
    _feature(
        "challenge.image_captcha",
        "图形验证码",
        "challenge",
        "multiple",
        ChallengeImageCaptchaConfig,
        description="选择识别方式并填写图形验证码；默认使用 ddddocr。",
    ),
    _feature(
        "challenge.grid_captcha",
        "九宫格验证码",
        "challenge",
        "multiple",
        ChallengeGridCaptchaConfig,
        requires=("vision",),
        description="使用视觉模型匹配目标参考图与九宫格，选择所有匹配单元并提交；未配置视觉模型时转人工处理。",
    ),
    _feature(
        "sign.button",
        "点击签到按钮",
        "sign",
        "multiple",
        SignButtonConfig,
        description="点击页面上的签到或打卡按钮。",
    ),
    _feature(
        "sign.iframe.image_captcha",
        "iframe 图像验证码签到",
        "sign",
        "multiple",
        SignIframeImageCaptchaConfig,
        description="在 iframe 中填写字段，选择识别方式并提交图像验证码；默认使用 ddddocr。",
    ),
    _feature(
        "sign.image_quiz",
        "图片答题签到",
        "sign",
        "multiple",
        SignImageQuizConfig,
        requires=("vision",),
        description="提取页面图片和选项，使用视觉模型选择答案并完成签到；未配置视觉模型时转人工处理。",
    ),
    _feature(
        "sign.unit3d_claim",
        "UNIT3D 领取",
        "sign",
        "multiple",
        SignUnit3dClaimConfig,
        description="处理 UNIT3D 站点的 Claim 按钮。",
    ),
    _feature(
        "action.navigate",
        "导航",
        "action",
        "multiple",
        ActionNavigateConfig,
        description="打开指定页面。",
    ),
    _feature(
        "action.click",
        "点击",
        "action",
        "multiple",
        ActionClickConfig,
        description="点击指定元素。",
    ),
    _feature(
        "action.fill",
        "填写",
        "action",
        "multiple",
        ActionFillConfig,
        description="填写输入框。",
    ),
    _feature(
        "action.wait",
        "等待",
        "action",
        "multiple",
        ActionWaitConfig,
        description="固定等待一段时间，或等待页面元素或文案出现。",
    ),
    _feature(
        "flow.jump",
        "条件跳转",
        "flow",
        "multiple",
        FlowJumpConfig,
        description="根据页面文字或选择器跳转到任务中的任意步骤，或重新开始任务。",
    ),
    _feature(
        "flow.result",
        "输出结果",
        "flow",
        "multiple",
        FlowResultConfig,
        description="按条件输出布尔结果和信息并结束当前站点任务；输出 false 时任务失败。",
    ),
    _feature(
        "post.buy_card",
        "购买补签卡",
        "post",
        "multiple",
        PostBuyCardConfig,
        description="按待补签日期自动补齐补签卡，或固定购买指定数量。",
    ),
    _feature(
        "post.resign",
        "补签",
        "post",
        "multiple",
        PostResignConfig,
        description="读取漏签日期并执行 NexusPHP 日历补签。",
    ),
    _feature(
        "post.resign_loop",
        "页面循环补签",
        "post",
        "multiple",
        PostResignLoopConfig,
        description=(
            "基于 pending 仅处理过去日期，通过页面循环点击补签，不发送旧补签 AJAX 请求；"
            "日历按当月筛选并排除相邻月，选择器匹配必须唯一；"
            "选中状态及 done 标记绑定目标日期，按钮文字必须包含“补签”；"
            "点击后交给后续步骤，循环返回后以目标日期 done 标记确认；未完成时按 max_retries 重试，站点须保证重复补签不重复扣卡；"
            "Playwright 选择器仅作模板，支持 {date}/{day}/{month}/{year}，不支持普通 CSS 花括号。"
        ),
    ),
    _feature(
        "post.resign_dialog",
        "弹窗按钮补签",
        "post",
        "multiple",
        PostResignDialogConfig,
        description=(
            "仅处理 pending 中的过去日期；入口点击仅打开唯一就绪弹窗，日期按钮点击直接消费补签卡；"
            "目标日期 done 或本次新出现成功提示，加稳定卡数恰好减少 1 才确认成功；"
            "找不到按钮开关不用于历史 unknown 自动消除。"
        ),
    ),
)

FEATURES: dict[str, Feature] = {feature.key: feature for feature in FEATURE_LIST}


FEATURE_ALIASES = {"sign.iframe_form": "sign.iframe.image_captcha"}


def get_feature(key: str):
    from app.features.plugin_registry import get_plugin_feature

    return FEATURES.get(FEATURE_ALIASES.get(key, key)) or get_plugin_feature(key)


def list_features() -> list:
    from app.features.plugin_registry import plugin_features

    return [*FEATURE_LIST, *plugin_features()]

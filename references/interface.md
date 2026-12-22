# 本地执行与 Agent 交付

## 给用户的交付状态

自然语言优先，只有用户或上游要求时输出单个 JSON 对象。字段为 status、image_generated、placements、issues。placements 每项有 id、用途 purpose、目标 target_size、实测 actual_size、文件 file、检查 review。未知值用 null。file 只填真实可访问、允许分享的产物，不能写客户电脑路径或未授权外链。仅写提示词时可加 prompt。

|情况|status|
|---|---|
|必须补充主图、款式或关键规格|need_input|
|只有策划或提示词|brief_ready|
|已有任务仍在生成，尚无结果|pending|
|只收到部分结果|partial|
|有明确缺陷|needs_revision|
|成图无法读回或未核完|review_pending|
|完成约定交付并由 Agent 核验所需各项|completed|
|执行出错且无可交付结果|error|

只有本次实际获得生成文件时 image_generated 才为 true。检查用户旧图保持 false。未完成项和理由在 issues 逐条列明。审核完成与图片可直接投放分开说明。

## 策划脚本

在技能目录运行。文件路径含空格时加双引号，UTF-8 JSON 可含 BOM。以下为可运行的零调用数据自检，保存为 plan.json。内容只供检查接口，不得用作商品创意。

    {
      "mode":"adapt","count":1,"reference":"A","identity":"接口测试物",
      "background":"keep","max_calls":0,
      "candidates":[{
        "question":"轮廓完整吗","evidence":"外沿可见","visual":"仅适配取景",
        "size":"1200x1200","quality":8,"supported":true,
        "tags":["原空间","中景","中心","静置","原光","看轮廓"],
        "geometry":{"kind":"isolated","part":"外沿","frame":[0.4,0.6],
          "contact":"rest","cues":"none","pose":"平放","support":"底部接触台面",
          "camera":"原视角","lighting":"保留落影","protect":"四周边缘"}
      }]
    }

    python -B scripts/plan.py plan.json result01

成功输出新目录，逐张 prompt-01.txt 等、待填 checks.json、任务清单 jobs.json。清单最后写入，缺失时不要启动后续操作。旧目录不覆盖。脚本只处理文本，不自动读取或提交商品图。通过附件别名在宿主附上主图。脚本输出的 brief_ready 始终表示未出图。max_calls 仅记录上限，由宿主按用户实际授权执行与记账，脚本不计费也不代管额度。

### 字段说明

- mode 取 explore、series 或 adapt。count 为目标张数，每批 1–16 张。explore 多图至少准备两倍候选，单图和其他模式至少同等候选，本地单批最多 48 项。用 slot 指定必选版位时所有有效候选都标明 1 至 count 的整数，最终每个编号一项。
- reference 只用主附件别名或文件名，不使用真实目录、链接或密钥。identity 为实物事实，exclude 为换背景时要排除的原物，换景必填；continuity 为系列统一要求，series 必填。background 可选 keep、replace，系列另支持 design。exact_scale 仅在要求真实尺度比较时为 true。layer_lock 为 true 时宿主必须保护商品图层。不具备能力请止于方案。
- max_calls 可选非负整数，默认等于 count，0 表示不应提交生图。最多为目标张数两倍，不代表已获授权。若例外重试也要计入上限。
- traits 可叠加 small、precision、wearable、flexible、clear、large、set、fit_reference，最后一项表示确有佩戴或手持参考。程序只对少数关键词补充风险标签，其他特性由 Agent 识别判定。
- 候选 question 为独立购买问题，evidence 写真实依据，visual 描述目标画面。size 为宽x高或宽:高。quality 按主指令评分，supported 由 Agent 确认事实依据。tags 为六项归一标签，依次为空间、景别、主体位置、使用状态、光影、购买意图。相同意义须使用相同标签。指定营销文字放 text，需 copy_approved 为 true，原样保存在 overlay，不进入底图提示词；不能往 visual 偷放主张。没有文案就省略。
- geometry 必填。kind 与 frame 见 [尺度说明](physical.md)。contact 取 rest 平放或自然落地、mounted 支架承托、worn 佩戴、held 手持、hanging 悬挂、installed 安装。cues 为 none 无标尺、distant 仅远景或 comparable 有强参照，最后一种只与 calibrated 配对。part 限定实际可测边界。pose 描述姿态，support 写接触点，camera 写机位，lighting 写光向与接触影，protect 写原标识和细节。
- calibrated 另填 product_mm、anchor_mm、anchor、anchor_frame、depth_ratio、source 和 parallel。依次为测量部位毫米宽、参照毫米宽、参照名、参照物占画宽比例、参照相机深度除以商品相机深度、来源说明、比较方向可靠的布尔确认。缺证据不可编值。
- 旧版 4.0 输入需为每项补 contact、cues，系列补 continuity，有文字补确认字段。旧角色标签与旧图无需加入发行包。程序按标签和声明筛查，不验证真伪或识别所有语义冲突。组合数不超过 50000 时枚举，否则使用限宽搜索，必要时分批。

## 审图脚本

将成图放在 result01 内，填 checks.json 对应的 file 为相对路径，box 为按显示方向修正后 [左,上,右,下] 的部位像素边界，右下为开区间。保留 id 与同目录 jobs.json。未完成图的 file 保持 null。模型或审图员实际观察后才填以下布尔字段，未知用 null。

|字段|确认内容|
|---|---|
|identity、support|原物和原字、承托与遮挡|
|light、scale|反射与阴影、相对尺度是否可信|
|background、claims|场景要求、销售承诺和配件|
|copy、layout|文字正确性、裁切与阅读|
|layer_verified|要求保护商品图层时核查图层|
|projection_confirmed、anchor_px|标定模式下核对朝向与深度后填 true 和完整参照宽度|

    python -B scripts/audit.py result01/checks.json

也支持无计划的旧图抽检。清单示意 [{"file":"图片.webp","part":"同一部位","box":[10,10,80,80]}]。无计划始终有待核项。框须手工或由视觉模型给出，不能自动定位。未提供部位名时只对同一部位组抽检。不要把不同部位混在同组。

    python -B scripts/review.py 参考图.webp 成图1.png 成图2.png

快速复核以工作目录为根，0 为参考图。对比字节、全图和四周色差，不同宽高比跳过色差。普通审图以清单目录为根。为保护本地数据，两种图片入口只接收目录内普通文件，不跟随链接、不接收网络地址。每图限 32 MiB、2400 万像素以内，静态 PNG、JPEG 或 WebP。整图先按显示方向归正，透明处按白底。色差仅作排序提示，不能检测全部商品变形或错字。

### 如何读结果

脚本返回单个 UTF-8 JSON。输入错误或无可读文件时退出码 2。其他情况退出码 0 代表完成检查，仍须读 status。缺件看 partial 或 awaiting_images，单项失败看 needs_revision，证据不足看 review_pending。checked 仅代表输入的确认项齐全且无数值告警。缺件可能与已读图缺陷并存，必须逐项查看 images。不要只看退出码。

全图与边缘按 96×96 缩略图平均绝对色差估算，分别低于 6、12 时提示相似。局部框进行微移对齐，色差低于 30 且宽占比相差不足 8 个百分点时提示姿态复核。标定宽比相对偏差超过 15% 提示返修。阈值均为经验值，纯色、同系列、透明或姿态改变均可能误报或漏报。工具不判断商用许可，不检验图中事实，不直接编辑或发布图片。

### 取景调整建议

只在绑定计划、提供测量框且有偏差时使用 correction。实物相对比例、支撑或光影错误须 restage 重排，不能只缩放全图。只有取景偏差时可给出 extend_background 扩图建议或 crop 裁切建议。需先确认 scale 和 support；预备裁切时额外填 protected_box，坐标同 box，必须包含不能损失的完整主体、阴影和排字区。无法兼顾会提示 recompose。建议坐标只针对中间画布，不自动修改任何照片。扩图须确认宿主能保护原图层。成图再按最终尺寸、占幅与主体重新验收。

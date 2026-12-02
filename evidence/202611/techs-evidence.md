# 2026年11月新技术证据与AI复核记录

> 样本窗口：2026-11-01—2026-11-18（截至当日，非全月）。脚本采集仅作发现线索；下列正式候选均由主代理回读企业官网、官方IR或企业署名原稿后裁定。企业自测数据不等于第三方认证。

## 1. 候选池分流结论

### 1.1 拟入 TECHS（13条，按发生/发布日期升序）

| 日期 | 技术对象 | 主复核结论 |
|---|---|---|
| 11-03 | 奥迪APP350电驱 | 收录：SiC逆变器、转子/定子及减速器机制明确，效率和能耗量化充分 |
| 11-04 | 小鹏GroundingPI | 收录：命名算法、公开基准及nuScenes离线评价齐全；必须明示非量产部署 |
| 11-05 | Allegro A81481/A17810 | 收录：48V PMIC与无磁电感扭矩 sensing 面向ADAS执行系统 |
| 11-06 | 福田AUMARK Z 8C超充系统 | 收录：车型事件按突破性8C/1.05MW技术角度撰写，不写普通上市 |
| 11-09 | 比亚迪SSC+FLASH Charging | 收录：光储充与闪充集成，10%-70%/97%时间明确 |
| 11-09 | 比亚迪机器人充电系统 | 拆分收录：视觉引导+触觉反馈+AVP，机制不同于闪充本体 |
| 11-10 | 蜂巢能源3.6kWh HEV电池 | 收录：大电量、材料体系、循环、密封和温域均有官方事实 |
| 11-11 | 丰田新方形锂离子电池 | 收录：横向端子机制成立；20%数据的比较基准未展开，证据中保留限制 |
| 11-11 | QuantumScape Osprey | 收录：全固态平台及低压力循环、快充数据齐全；1100Wh/L为预测值 |
| 11-13 | Warwick SV Electrostatic Sound | 收录：页面发布日期为11-13，稿内dateline为11-11，按页面发布日期入表 |
| 11-16 | 奔驰Hands-Free Highway Assist/MB.DRIVE ASSIST PRO | 收录：官方功能预告，2027年推广，不写成已交付或已获UN认证 |
| 11-16 | 通用虚拟安全工程 | 收录：CAE仿真机制、9.2万次虚拟碰撞和80%工程占比明确；不取代物理测试 |
| 11-17 | 日产菠萝叶纤维NFRP外覆盖件 | 收录：世界首创资格事实和材料工艺满足准入，无性能MPa数据不编造 |

### 1.2 SIGNALS / 挂起 / 舍弃

- **SIGNALS**：小鹏11-01披露10月交付50,237台；蜂巢11-05披露1—9月装机25.7GWh；宝马11-10披露Gen6实车5,886.7km长测；蜂巢11-10披露动力电芯出货第8；小鹏11-16披露Q3财报；FORVIA 11-17披露雷达订单。均不是本期新技术本体。
- **SIGNALS候选**：现代汽车集团11-05发布多路径电动化路线，缺独立新技术对象与量化性能，不按TECHS处理。
- **挂起**：Lumissil/BMW 800V “No New Wire” PLC已有完整电池系统双向通信验证，但现有26维中缺少可成立的强关联，待补车规EMC或可靠性量化后重评，不硬挂EMC。
- **舍弃**：Microchip LAN9324x/LAN9322x虽具备车规以太网技术事实，但核心为通用E/E网络部件，现有证据不能形成26维强关联；ams OSRAM AS7100官网未标发布日期，11月日期仅媒体记录，暂不收录。
- **舍弃**：Brembo GP4为MotoGP摩托车专用赛件，Valeo ARAS为摩托车两项 Wheeler 场景，均不纳入本期汽车月报。
- **舍弃**：BNEF Tier 1属于奖项排名，不冒充技术；日产“全球每年5000万吨菠萝叶废弃”只作原料背景，不当作材料性能指标。
- **11月18日补检**：新增命中主要为既有BYD补能事件的媒体再报道、海外整车首发及OTA线索；未获得可新增且同时满足命名技术对象、机制/量化/资格事实和26维强关联的官方条目，因此TECHS仍保持13条，不以重复报道凑数。

## 2. 官方原文与ABCD评分

### t01｜奥迪APP350电驱（11-03）
- URL：https://www.audi.com/en/media-releases/low-energy-consumption-and-high-comfort-the-electric-drive-in-the-new-audi-a2-e-tron-18432
- 原文锚点：“efficiencies of more than 97 percent”；“rotor thickness was reduced by more than 30 percent”；“350 Nm”；“12.8 kWh/100 km according to the WLTP cycle”；转子段交错布置及电流谐波补偿用于降低噪声。
- 冲突/边界：12.8kWh/100km为140kW车型+可选效率包的WLTP值，不能外推全系。
- ABCD：energy A3/B3/C3/D3=12 strong；nvh A3/B0/C2/D2=7 weak；power A2/B2/C2/D2=8 weak（非本次核心突破维度，C≠3）。

### t02｜小鹏GroundingPI（11-04）
- URL：https://www.xpeng.com/news/01a1a60de92ba181a8f48a02aa970133
- 原文锚点：4B参数；34项感知基准平均73.68，对比GPT-6 Astra 71.54；nuScenes开环轨迹预测平均误差0.296m。
- 冲突/边界：官方明确下游结果为仿真和离线评价，不构成商业产品集成或部署承诺。
- ABCD：adas A3/B3/C3/D3=12 strong；不增设弱关联。

### t03｜Allegro A81481/A17810（11-05）
- URL：https://www.allegromicro.com/en/about-allegro/newsroom/press-releases/2026/48v-power-and-precision-sensing-solutions-for-adas
- 原文锚点：A81481为“industry’s first single-chip true 48V PMIC”，BOM最高降50%；A17810无需磁体和复杂屏蔽测量转向扭矩；面向转向、制动等ADAS执行骨干。
- 冲突/边界：50%为企业BOM估算，不等于整车成本下降；未披露客户首搭。
- ABCD：adas A3/B0/C3/D3=9 strong；handling A3/B0/C2/D2=7 weak。

### t04｜福田AUMARK Z 8C超充系统（事件11-06，稿发11-09）
- URL：https://www.globenewswire.com/news-release/2026/11/09/3399105/0/en/baic-foton-unveils-supercharging-strategy-to-advance-global-smart-energy-ecosystem.html
- 原文锚点：“8C charging and 1.05MW peak power…20% to 80% in eight minutes”；平台电池4C以上、效率95%、6500次以上循环。
- 冲突/边界：8C与1.05MW为AUMARK Z，4C/6500圈属于其整体超充架构，字段不得混写；电芯型号和测试温度未披露。
- ABCD：charging A3/B3/C3/D3=12 strong；durability A2/B2/C2/D2=8 weak。

### t05｜比亚迪SSC+FLASH Charging（11-09）
- URL：https://www.byd.com/fr/news-list/byd-devoile-la-toute-premiere-station-au-monde-a-integrer-energie-solaire-stockage-flash-charging-et-systeme-de-recharge-robotise-en-plein-desert-dabu-dhabi
- 原文锚点：官方称全球首个集太阳能、储能、FLASH Charging和机器人充电于一体的站点；10%-70%五分钟、10%-97%九分钟。
- 冲突/边界：站点功率和第三方复测未披露；2027年6000站为规划，移SIGNALS背景，不当既成事实。
- ABCD：charging A3/B3/C3/D3=12 strong；emissions A2/B0/C2/D2=6 weak。

### t06｜比亚迪机器人充电系统（11-09）
- URL：同t05。
- 原文锚点：机械臂自动定位并打开充电口、插接连接器；视觉引导和触觉反馈保证对齐与连接；与AVP衔接。
- 冲突/边界：机器人寿命、异常处置和量产部署节奏未披露；与t05按不同机制拆分，不重复挂弱维度。
- ABCD：charging A3/B0/C3/D3=9 strong；adas A2/B0/C2/D2=6 weak。

### t07｜蜂巢能源3.6kWh HEV电池（11-10）
- URL：https://www.svolt.cn/news/271
- 原文锚点：电量较传统HEV电池翻倍；35,000圈（室温、20%—85% SOC、5C/5C）；瞬时65C；IP68、1m水深48h；-35—60℃；130℃热箱；侧四层/底六层防护。
- 冲突/边界：循环条件必须随指标保留；2027Q1的5.1kWh磷酸铁锂为规划，不写成已量产。
- ABCD：energy A3/B3/C3/D3=12 strong；durability A2/B2/C2/D2=8 weak；waterproof A2/B2/C2/D2=8 weak。

### t08｜丰田新方形锂离子电池（11-11）
- URL：https://pressroom.toyota.com/toyota-powers-whats-next-in-mobility-and-manufacturing/
- 原文锚点：“places terminals horizontally…approximately 20% lower battery height and 20% higher efficiency”。
- 冲突/边界：官方未展开20%的比较基准、测试工况及量产型号，正式文案只按官方相对量表述，不推导续驶里程。
- ABCD：energy A3/B3/C3/D3=12 strong；不增设弱关联。

### t09｜QuantumScape Osprey（11-11）
- URL：https://ir.quantumscape.com/news-releases/news-release-details/quantumscape-expands-commercial-roadmap-osprey-open-all-solid
- 原文锚点：陶瓷隔膜+无负极锂金属+硫化物固态正极；1atm下1000循环约80%保持率；10%-80%五分钟；低于-20℃运行；约1100Wh/L为projected。
- 冲突/边界：早期小样测试，官方前瞻性声明明确放大和商业电芯仍存在风险。
- ABCD：durability A3/B3/C3/D3=12 strong；charging A2/B2/C2/D2=8 weak；energy A2/B2/C2/D2=8 weak。

### t10｜Warwick SV Electrostatic Sound（页面11-13，稿内11-11）
- URL：https://warwickacoustics.com/automotive/news/sv-electrostatic-sound-system-in-range-rover-sv/
- 原文锚点：全球首个量产车载静电音响；高压静电影膜位于双穿孔金属板间并形成近平面波；21块面板、55个发声单元；扬声器最高减重/节能各90%、无稀土且100%可回收。
- 冲突/边界：90%均为“up to”，不能写成系统实测均值；页面与稿内日期不一致，采用页面发布日期。
- ABCD：infotainment A3/B0/C3/D3=9 strong；energy A2/B2/C2/D2=8 weak；recycle A2/B2/C2/D2=8 weak。

### t11｜奔驰Hands-Free Highway Assist/MB.DRIVE ASSIST PRO（11-16）
- URL：https://media.mbusa.com/news/mercedes-benz-to-bring-hands-free-highway-driving-and-point-to-point-driving-assistance-to-the-us
- 原文锚点：10摄像头+5雷达+12超声波、254TOPS；符合条件的高速公路脱手最高85mph；SAE L2；美国2027年推广。
- 冲突/边界：MB.DRIVE ASSIST PRO在中国2025年已搭载，本月增量是美国脱手功能与推广计划；不得写成全球首发或已获UN R171认证。
- ABCD：adas A3/B3/C3/D3=12 strong；safeprevent A2/B0/C2/D2=6 weak。

### t12｜通用虚拟安全工程（11-16）
- URL：https://news.gm.com/home.detail.html/Pages/news/us/en/2026/nov/1116-virtual-safety-engineering-silverado-1500.html
- 原文锚点：CAD/CAE仿真覆盖不同碰撞模式、乘员尺寸和坐姿；约92,000次虚拟碰撞、约80%被动安全工程在虚拟世界完成、近2PB数据；迭代由数月缩至数周。
- 冲突/边界：官方明确虚拟工程不替代物理碰撞；92,000次是研发覆盖量，不是碰撞安全性能分数。
- ABCD：crash A3/B2/C3/D3=11 strong；不增设弱关联。

### t13｜日产菠萝叶纤维NFRP外覆盖件（11-17）
- URL：https://global.nissannews.com/en/releases/release-c5a0ff62941ac0c52350a63ad4339a4c
- 原文锚点：全球首个使用菠萝叶纤维NFRP的汽车外覆盖件；纤维经扁丝、织物及树脂预浸料工艺成型；官方称全球每年逾5000万吨菠萝叶未被利用。
- 冲突/边界：未披露拉伸强度、减重率和碳足迹，正文写“量化性能待官方文件验证”；5000万吨是原料量，不作性能参数。
- ABCD：recycle A3/B0/C3/D3=9 strong；emissions A2/B0/C2/D2=6 weak。

## 3. 产业信号官方来源

- 小鹏10月交付：https://www.xiaopeng.com/news/company_news/5611.html （50,237台；海外13,326台）。
- 蜂巢装机：https://www.svolt.cn/news/270 （1—9月25.7GWh、全球第9；海外13.1GWh、第8，企业援引SNE Research）。
- 蜂巢出货：https://www.svolt.cn/news/272 （动力电芯第8、乘用车第7，企业援引InfoLink）。
- 宝马Gen6长测：https://newsroom.bmwgroup.com/global/2-hours-46-minutes-of-charging-for-58867-km-from-the-north-cape-to-tarifa-in-the-new-bmw-i3-50-xdrive （5,886.7km；12.5kWh/100km；充电2h45m54s）。
- 小鹏Q3：https://www.xiaopeng.com/news/company_news/5621.html （营收242.8亿元、交付118,390台、综合毛利率18.9%）。
- FORVIA订单：https://www.forvia.com/en/press/forvia-hella-wins-series-production-radar-orders-leading-chinese-car-manufacturers （订单信号，不作新技术）。

## 4. AI封版复核

- 封版复核修正：非核心受益维度的机制直接性按A2计分，所有weak分值均已回落至5—8分；不得以C≠3为由保留9分以上weak。
- 13条均有命名对象、至少一种实质内容和汽车产业相关性；车型事件仅保留8C超充这一突破性技术角度。
- 每条恰好1个strong，strong与拟写point首句领域词一致；weak不超过2个。
- 预测、规划、企业自测、离线研究和日期冲突均保留边界，不改写成第三方认证或量产事实。

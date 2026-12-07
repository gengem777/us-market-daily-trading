# 期货 CTA 挖因子文献综述 v0

日期：2026-12-07。作者：Grace。  
范围：期货与商品因子，不重复 Vincent 的股票文献。  
状态：50 篇学术文献已列入。券商与期货公司金工研报只列入本轮核对过标题、日期或原文的篇目，目前 18 篇，不把未见原文的题目凑成 50。

已冻结的基线不变：3/6/12 个月时序动量，加待证伪的期限结构 Carry。本综述不把新因子写进回测。每条新因子若以后要测，先登记进 `research/experiments/futures_cta_registry.csv`，并且只用 2018 年底以前的数据。

## 结论

动量并不只是一个指标。文献里至少有四条不同的路：时序动量、截面动量、曲线动量（近远月收益差），以及动量在高波动和趋势拐头时的崩溃。国内研报把它们并进“动量因子”后，再按样本内夏普挑回溯期，这是过拟合的主要来源，不是新 alpha。

和动量互补、证据也跨市场的，仍然是期限结构 / Carry：贴水品种获得展期和便利收益，升水品种相反。国内 2015 年夜盘之后、以及 2024 年黑色期限结构季节性反常时，这条因子会变弱。所以 Carry 继续当待证伪候选，不按研报里的样本内夏普采纳。

值得作为第二阶段、但现在不进组合的只有三条，而且每条都要先解决数据时点：

1. 基差动量：近月与次近月过去收益之差，刻画曲线斜率和曲率的变化。Boons and Prado (2019) 在海外商品上有证据。国内研报显示它对合约选择很敏感，主力连续和活跃近月不是一回事。
2. 库存变化：去库快的品种做多、累库快的做空。东证和华泰期货都把它做成截面因子，并强调库存发布时间必须滞后。这是基本面因子，不是价格因子的又一种变形。
3. 套保压力 / 持仓：商业持仓、会员净多空变化。学术上对应 hedging pressure。国内会员排名公布晚、最优参数往往很短、对手续费敏感，华泰期货自己也写了这个限制。

波动率、偏度、流动性、宏观 beta 更适合做风险和品种过滤，不适合先当成又一个收益因子。机器学习选因子（Gu, Kelly, Xiu）和因子动物园纠偏（Harvey, Liu, Zhu；Feng, Giglio, Xiu）用来限制试验次数，不用来从全样本里挖一个新信号。

国内金工报告里的高夏普不能直接引用。常见问题是：后复权主力、不计或少计手续费、在全样本上挑参数、没有把 2019 年以后留成完全样本外。银河期货 2025 年的五因子合成明确不计手续费并用后复权主力，只能当候选名单。

## 因子怎么读

| 家族 | 学术上在问什么 | 和冻结基线的关系 |
| --- | --- | --- |
| 时序动量 | 过去 1–12 个月收益的符号能否预测下一期 | 已冻结。多周期等权，不挑单一窗口 |
| 截面动量 | 过去强的品种是否继续强 | 不进第一版。和时序动量相关高，国内参数面很大 |
| Carry / 期限结构 | 曲线贴水是否带来预期收益 | 已列为待证伪袖。要真实近远月和到期日 |
| 基差动量 | 曲线形状的变化，而不只是水平 | 第二阶段。必须逐合约 |
| 套保压力、持仓 | 商业头寸和投机头寸谁在付溢价 | 第二阶段。公布时点晚于持仓日 |
| 库存、仓单、基差 | 供需缓冲和期现收敛 | 第二阶段。库存发布日必须滞后 |
| 波动、偏度、流动性 | 风险和交易摩擦 | 只做过滤或稳健性，不单列收益袖 |
| 价值 | 远月相对现货或长期价格是否便宜 | 和 Carry 重叠。先不要另开袖 |

## 学术文献 50 篇

下面每条只保留能用的一点，不复述原文回测数字。

1. Keynes (1930), *A Treatise on Money*。正常贴水：生产者付费把价格风险转给投机者。
2. Kaldor (1939), Speculation and Economic Stability。便利收益：库存低时持有现货有额外好处。
3. Working (1949), The Theory of the Price of Storage, *American Economic Review*。库存决定曲线升贴水。
4. Brennan (1958), The Supply of Storage, *American Economic Review*。把仓储供给写成可检验的库存—价差关系。
5. Cootner (1960), Returns to Speculators: Telser versus Keynes, *Journal of Political Economy*。正常贴水不是每段样本都成立。
6. Fama and French (1987), Commodity Futures Prices, *Journal of Business*。期货价格同时含预期现货变化和风险溢价，二者很难分开。
7. Hirshleifer (1988), Residual Risk, Trading Costs, and Commodity Futures Risk Premia, *Review of Financial Studies*。套保压力只有在风险不能被完全分散时才留下溢价。
8. Bessembinder (1992), Systematic Risk, Hedging Pressure, and Risk Premiums in Futures Markets, *Journal of Finance*。同时检验系统风险和套保压力。
9. de Roon, Nijman and Veld (2000), Hedging Pressure Effects in Futures Markets, *Journal of Finance*。本品种和关联品种的套保压力都影响溢价。
10. Fung and Hsieh (1997), Empirical Characteristics of Dynamic Trading Strategies, *Review of Financial Studies*。趋势策略的收益不像静态多头。
11. Fung and Hsieh (2001), The Risk in Hedge Fund Strategies: Theory and Evidence from Trend Followers, *Review of Financial Studies*。趋势跟随在极端行情里有类似看涨期权的收益。
12. Erb and Harvey (2006), The Strategic and Tactical Value of Commodity Futures, *Financial Analysts Journal*。商品组合的收益很大一部分来自展期，而不是现货上涨。
13. Gorton and Rouwenhorst (2006), Facts and Fantasies about Commodity Futures, *Financial Analysts Journal*。长期商品期货与股债的相关低，收益不等于现货收益。
14. Miffre and Rallis (2007), Momentum Strategies in Commodity Futures Markets, *Journal of Banking and Finance*。商品截面动量在多空组合里存在。
15. Szakmary, Shen and Sharma (2010), Trend-following trading strategies in commodity futures, *Journal of Banking and Finance*。双均线和通道趋势在多个品种上有同向结果。
16. Fuertes, Miffre and Rallis (2010), Tactical allocation in commodity futures markets, *Journal of Banking and Finance*。动量加期限结构优于单独使用。
17. Moskowitz, Ooi and Pedersen (2012), Time Series Momentum, *Journal of Financial Economics*。58 个期货和远期上，过去 12 个月收益的符号有预测力，部分在更长期反转。
18. Hong and Yogo (2012), What does futures market interest tell us, *Journal of Financial Economics*。未平仓量的变化含有价格之外的宏观和收益信息。
19. Asness, Moskowitz and Pedersen (2013), Value and Momentum Everywhere, *Journal of Finance*。价值和动量在商品里也存在，而且全球相关。
20. Gorton, Hayashi and Rouwenhorst (2013), The Fundamentals of Commodity Futures Returns, *Review of Financial Studies*。库存通过便利收益解释商品期货的截面收益。
21. Basu and Miffre (2013), Capturing the risk premium of commodity futures, *Journal of Banking and Finance*。用套保压力构建商品多空组合。
22. Tang and Xiong (2012), Index Investment and the Financialization of Commodities, *Financial Analysts Journal*。指数资金提高了商品之间以及商品和股票的相关性。
23. Acharya, Lochstoer and Ramadorai (2013), Limits to arbitrage and hedging, *Journal of Financial Economics*。生产者套保需求和投机者资金约束一起决定溢价。
24. Szymanowska, de Roon, Nijman and van den Goorbergh (2014), An Anatomy of Commodity Futures Risk Premia, *Journal of Financial Economics*。把现货溢价和期限溢价分开。
25. Lempérière, Deremble, Seager, Potters and Bouchaud (2014), Two centuries of trend following, *Journal of Investment Strategies*。趋势在很长历史里都在，而且更像小幅持续而不是少数暴利。
26. Daskalaki, Kostakis and Skiadopoulos (2014), Are there common factors in individual commodity futures returns?, *Journal of Banking and Finance*。商品截面不能照搬股票因子模型。
27. Fuertes, Miffre and Fernandez-Perez (2015), Commodity strategies based on momentum, term structure and idiosyncratic volatility, *Journal of Banking and Finance*。第三个因子是特质波动，增益有限，要防参数叠加。
28. Barroso and Santa-Clara (2015), Momentum has its moments, *Journal of Financial Economics*。动量崩溃可以用已实现波动提前缩小仓位。
29. Bailey and López de Prado (2014), The Deflated Sharpe Ratio, *Journal of Portfolio Management*。试过的变体越多，同样的夏普越不可信。
30. Harvey, Liu and Zhu (2016), …and the Cross-Section of Expected Returns, *Review of Financial Studies*。大量因子被发表之后，新因子的门槛要提高。
31. Daniel and Moskowitz (2016), Momentum crashes, *Journal of Financial Economics*。动量在恐慌后的反弹里会集中亏损。
32. Moreira and Muir (2017), Volatility-Managed Portfolios, *Journal of Finance*。用已实现波动缩放仓位，但实现时只能用滞后波动。
33. Hurst, Ooi and Pedersen (2017), A Century of Evidence on Trend-Following Investing, *Journal of Portfolio Management*。1880–2016、67 个市场，趋势在各个年代平均为正。
34. Baltas and Kosowski, Demystifying Time-Series Momentum Strategies。更稳的波动估计和趋势过滤能降低换手；品种之间相关升高时，分散化会失效。
35. Koijen, Moskowitz, Pedersen and Vrugt (2018), Carry, *Journal of Financial Economics*。Carry 是现货价格不变时期货的收益，跨商品、债券、货币和股指都有，但暴露衰退和流动性风险。
36. Levine, Ooi, Richardson and Sasseville (2018), Commodities for the Long Run, *Financial Analysts Journal*。把现货收益和贴水收益拆开之后，商品的长期溢价才看得清。
37. Fernandez-Perez, Frijns, Fuertes and Miffre (2018), The skewness of commodity futures returns, *Journal of Banking and Finance*。做多偏度较低的商品。国内单因子并不稳，见华泰期货（五）。
38. Boons and Prado (2019), Basis-Momentum, *Journal of Finance*。近月与次近月过去 12 个月收益之差，含有曲线斜率和曲率的变化。
39. Bakshi, Gao and Rossi (2019), Understanding the Sources of Risk Underlying the Cross Section of Commodity Returns, *Review of Financial Studies*。商品截面收益要同时看平均收益、波动和偏度的定价。
40. Kang, Rouwenhorst and Tang (2020), A Tale of Two Premiums, *Journal of Finance*。套保者和投机者的头寸对应两种不同溢价。
41. Menkhoff, Sarno, Schmeling and Schrimpf (2012), Currency momentum strategies, *Journal of Financial Economics*。货币动量说明趋势不是商品市场独有。
42. Lustig, Roussanov and Verdelhan (2011), Common risk factors in currency returns, *Review of Financial Studies*。货币 Carry 是一类风险，不是无风险利差。
43. Hamill, Rattray and Van Hemert (2016), Trend Following: Equity and Bond Crisis Alpha, *Journal of Alternative Investments*。趋势在股债危机里的收益，是配置理由，不是参数选择理由。
44. Garg, Goulding, Harvey and Mazzoleni, Breaking Bad Trends。趋势的主要亏损来自拐头和来回震荡，只做波动过滤不够。
45. Baz, Granger, Harvey, Le Roux and Rattray (2015), Dissecting Investment Strategies in the Cross Section and Time Series。把时序和截面的趋势、价值和 Carry 放在同一张图里，避免重复计算。
46. Novy-Marx (2012), Is Momentum Really Momentum?, *Journal of Financial Economics*。中期动量和最近一个月的反转不是同一个东西。冻结基线用 3/6/12 个月，不用最近一个月。
47. Miffre (2016), Long-short commodity investing: A review of the literature, *Journal of Commodity Markets*。商品多空因子的综述，正好用来限制我们自己再发明一遍。
48. Gu, Kelly and Xiu (2020), Empirical Asset Pricing via Machine Learning, *Review of Financial Studies*。机器学习能拟合大量特征，也最容易把样本内噪声当成因子。
49. Feng, Giglio and Xiu (2020), Taming the Factor Zoo, *Journal of Finance*。新因子要在已经有的因子之外还提供定价信息。
50. Bailey, Borwein, López de Prado and Zhu, The Probability of Backtest Overfitting。选择偏差会让回测夏普系统性偏高。和 Deflated Sharpe 一起，作为以后交 Chak 的扣减规则。

## 已核对的金工研报

这些篇目的标题和日期来自原文、期货公司页面或研究院公开摘要。研报里的夏普只说明他们当时怎么测，不进入我们的绩效。

1. 华泰期货，罗剑，2017-08-25，《CTA 量化策略因子系列（一）：波动率因子》。波动率用来给动量择时，不是单独做多高波动。
2. 华泰期货，2017-09-25，《CTA 量化策略因子系列（二）：动量因子》。区分时序动量和截面动量；多周期组合是为了避开单一最优回溯期。2015 年 6 月夜盘前后结果不同。
3. 华泰期货，2017-10-25，《CTA 量化策略因子系列（三）：期限结构因子》。用展期收益做截面多空。60/120 日持有在他们样本里较稳，但夜盘后变弱。
4. 华泰期货，罗剑，2017-11-24，《CTA 量化策略因子系列（四）：因子组合与择时》。动量和期限结构在不同年份互补。他们的波动率切换规则是样本内设计，我们不直接搬。
5. 华泰期货，罗剑，2017-12-25，《CTA 量化策略因子系列（五）：偏度与峰度因子》。国内单因子偏度没有稳定超额；峰度被他们用来剔除品种。只可作为过滤候选。
6. 华泰期货，罗剑，2018-03-30，《CTA 量化策略因子系列（六）：商品成交持仓排名因子（上）》。会员持仓变化与动量相关不高，但短持有期对手续费敏感，郑商所套保数据不完整。
7. 华泰期货，罗剑，2018-03-30，《CTA 量化策略因子系列（七）：商品动量因子新升级》。在动量失效期用波动和期限结构改造动量。这是在亏损之后改定义，不能当样本外证据。
8. 华泰期货，陈辰、何绪纲、镇谌博，2021-07-14，《Curve 因子与基差动量因子》。Curve 是做多远月、做空近月的期限溢价；基差动量再拆成斜率和曲率。他们发现国内基差动量对价差的预测弱于 Boons and Prado 的外盘结果。
9. 华泰期货，2023-08-23，《基本面量化策略系列之一：库存因子》。时序用历史分位，截面用去库速度。数据要统一到发布之后的下一个交易日。
10. 华泰期货，2024-11-13，量化专题里的策略环境分析。2024 年趋势修复，期限结构和基差受黑色升贴水季节性反常拖累，库存策略相对稳。说明 Carry 会在曲线机制改变时失效。
11. 东证衍生品研究院，2020-05-06，《库存因子在商品组合策略中的应用》。库存环比做截面，同比更适合单品种。发布滞后和春节季节性都写进了规则。
12. 东证期货，2022-03-23，《商品因子系列（一）：商品多因子模型框架再探究》。先定框架再加因子。我们沿用这个顺序。
13. 东证期货，王冬黎，2022-12-31，《商品因子系列（二）：期限结构因子收益来源剖析与优化》。展期收益要拆来源，不能只留一个样本内参数。
14. 东证衍生品研究院，2025-06-29，《商品因子系列（五）：解锁商品期限结构因子的潜在价值》。短端曲线比长端有用；和动量混合之前，先固定混合规则。他们给出的 2025 年收益不是我们的样本外。
15. 银河期货，孙锋、武文韬、王阳，2025-05-30，《商品期货 CTA 截面策略初探》。候选是动量、展期、基差动量、偏离动量、收益率—成交量相关。回测不计手续费，用后复权主力。只收候选，不收夏普。
16. 国贸期货，2024-05-31，《多因子系列（1）：动量因子构建》。记录了震荡市里动量回撤，以及多周期相对单一周期更稳。
17. 中信建投期货，2024-01-31，《量化 CTA 风格因子跟踪》。把动量、期限结构、贝塔、波动、偏度、持仓做成可跟踪的风格，而不是每周重新挑赢家。
18. 湘财证券，邢维洁，2025-12-26，《CTA 系列专题三：商品期货的多因子应用之因子筛选》。他们的筛选结论是展期收益最稳，仓单是反向因子，持仓类普遍弱，动量在周频上失效。这和“哪里都用动量”正好相反。筛选本身如果看了全样本，仍要计入试验次数。

券商篇目还没有到 50。缺的是尚未核对标题的报告，不在这里用近似名字补齐。东证系列（三）、（四）和华泰持仓因子下篇就属于这种，等见到原文再加。

## 下一步，仍然不是加因子

数据源和 22 个品种已经冻结。报价不超过 100 美元之前不下载。下载之后，先做 2018 年底以前的数据审计，检查到期日、成交量、持仓量和发布时点。基线动量和 Carry 过审之前，不把基差动量、库存或持仓加进组合。

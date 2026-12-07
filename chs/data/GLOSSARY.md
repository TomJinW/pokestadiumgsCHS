# 术语表(翻译一致性)
- 宝可梦名: `data/pokemon_names.tsv`(图鉴编号 / 中文名 / 日文名)。
- 招式名、道具名、训练家职业名、图鉴文本、属性名等,GB 汉化版里已有成品中文,**必须沿用,不要自创**:
  - 招式名: `/Users/tom/Developer/Pokemon_Current/pokegoldjpn/pokegoldjpn/data/moves/names.asm`(按招式编号顺序),招式说明 `.../data/moves/descriptions.asm`
  - 道具名/说明: `.../data/items/names.asm`、`.../data/items/descriptions.asm`
  - 训练家职业: `.../data/trainers/class_names.asm`
  - 图鉴: `.../data/pokemon/dex_entries/{gold,silver}/*.asm`
  - 属性名: `.../data/types/`;地名: `.../data/maps/`、`constants/`;其他文本 `.../data/text/`、`.../data/battle/`
  - GB 日版原文在 `/Users/tom/Developer/Pokemon_Current/pokegoldjpn/pokecrystaljpn` 或对应 `pokegoldjpn` 的 git 历史/注释里,可用来按日文原文对位。
- 风格: 简体中文,口语、简短;保持原有语气(博士讲话爱用"~")。宝可梦官方中文译名风格(皮卡丘、小锯鳄等)。

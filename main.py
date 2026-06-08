#!/usr/bin/env python3
"""
断箭 (Broken Arrow) 载具伤害计算器
====================================
基于游戏机制精确计算动能弹和化学能弹对装甲目标的伤害。

伤害机制说明：
  动能弹 (AP/Kinetic):  穿深受距离影响，近高远低，穿深不足50%装甲时无法击穿
  化学能弹 (HEAT/HE):   穿深固定不受距离影响，总会造成伤害但效率随穿深递减

用法：
  python main.py                          # 交互模式
  python main.py --type kinetic --pen 800 --dmg 25 --armor 700 --hp 100
  python main.py --type heat   --pen 600 --dmg 30 --armor 800 --hp 120
"""

import math
import sys
import argparse

# ─── Windows 编码兼容 ──────────────────────────────────────
# 强制 UTF-8 输出，解决 GBK 控制台无法打印 emoji 的问题
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        import io

        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer, encoding="utf-8", errors="replace"
        )


# ─── 伤害计算核心 ─────────────────────────────────────────


def calc_kinetic(penetration: float, armor: float, base_damage: float) -> tuple[float, float, str]:
    """
    动能弹伤害计算（三步判定规则）

    参数:
        penetration : 当前距离下的穿甲深度
        armor       : 目标装甲抗穿值
        base_damage : 弹药面板单发伤害

    返回:
        (实际伤害, 伤害倍率, 判定结果描述)
    """
    if armor <= 0:
        return base_damage, 1.0, "目标无装甲，全额伤害"

    ratio = penetration / armor

    if ratio >= 1.0:
        # 击穿：100% 伤害
        damage = base_damage
        mult = 1.0
        desc = f"✅ 击穿！穿深/装甲 = {ratio:.2f}，全额伤害"
    elif ratio >= 0.5:
        # 半穿：10% ~ 100% 线性递减
        # ratio=0.5 → 10%, ratio=1.0 → 100%
        mult = 0.1 + (ratio - 0.5) / 0.5 * 0.9
        damage = base_damage * mult
        desc = f"⚠️ 半穿… 穿深/装甲 = {ratio:.2f}，伤害倍率 = {mult:.1%}"
    else:
        # 未击穿：0 伤害
        damage = 0.0
        mult = 0.0
        desc = f"❌ 未击穿！穿深/装甲 = {ratio:.2f}，无法造成伤害"

    return damage, mult, desc


def calc_heat(penetration: float, armor: float, base_damage: float) -> tuple[float, float, str]:
    """
    化学能 / HEAT 弹伤害计算（高斯曲线 / 对数拟合）

    锚点（来自游戏实测）：
      - 穿深 = 抗破值的 0.5 倍 → 20% 伤害
      - 穿深 = 抗破值的 1.0 倍 → 50% 伤害
      - 穿深 = 抗破值的 2.0 倍 → 80% 伤害

    公式：伤害倍率 = 0.5 + 0.3 × log₂(穿深 / 装甲)
    区间约束在 [5%, 85%] 内。

    参数:
        penetration : 破甲深度（固定值）
        armor       : 目标装甲抗破值
        base_damage : 弹药面板单发伤害

    返回:
        (实际伤害, 伤害倍率, 判定结果描述)
    """
    if armor <= 0:
        return base_damage, 1.0, "目标无装甲，全额伤害"

    if penetration <= 0:
        return 0.0, 0.0, "穿深为 0，无效果"

    ratio = penetration / armor

    # 对数公式拟合高斯曲线
    # damage = 0.5 + 0.3 × log₂(ratio)
    mult = 0.5 + 0.3 * math.log2(ratio)

    # 约束在 [5%, 85%]
    mult = max(0.05, min(0.85, mult))
    damage = base_damage * mult

    # 按实际伤害判定效果等级
    if damage > 9:
        verdict = "重创"
    elif damage >= 5:
        verdict = "有效"
    elif damage >= 3:
        verdict = "较为有效"
    elif damage >= 1:
        verdict = "效果较差"
    else:
        verdict = "无效果"

    desc = (
        f"🔸 {verdict} | 穿深/装甲 = {ratio:.2f} | "
        f"伤害倍率 = {mult:.1%} | 实际伤害 = {damage:.1f}"
    )
    return damage, mult, desc


# ─── 辅助函数 ─────────────────────────────────────────────


def calc_shots_to_kill(damage_per_shot: float, target_hp: float) -> int:
    """计算消灭目标所需攻击次数"""
    if damage_per_shot <= 0:
        return float("inf")  # 永远无法消灭
    return math.ceil(target_hp / damage_per_shot)


def format_result(
    ammo_type: str,
    penetration: float,
    base_damage: float,
    armor: float,
    target_hp: float,
    actual_damage: float,
    mult: float,
    desc: str,
) -> str:
    """格式化输出结果"""
    shots = calc_shots_to_kill(actual_damage, target_hp)
    type_label = "动能弹 (AP/Kinetic)" if ammo_type == "kinetic" else "化学能弹 (HEAT/HE)"

    lines = [
        "",
        "╔══════════════════════════════════════════╗",
        "║      🎯 断箭 载具伤害计算结果           ║",
        "╚══════════════════════════════════════════╝",
        "",
        "┌─── 输入参数 ────────────────────────────",
        f"│ 弹药类型      : {type_label}",
        f"│ 穿甲/破甲深度 : {penetration:.0f}",
        f"│ 弹药单发伤害  : {base_damage:.1f}",
        f"│ 目标装甲      : {armor:.0f}",
        f"│ 目标血量      : {target_hp:.0f}",
        "├─── 判定过程 ────────────────────────────",
        f"│ {desc}",
        "├─── 计算结果 ────────────────────────────",
        f"│ 单发实际伤害  : {actual_damage:.1f}  (原始 {base_damage:.1f} × {mult:.1%})",
    ]

    if shots == float("inf"):
        lines.append("│ ⛔ 消灭所需次数 : ∞（永远无法消灭）")
    else:
        lines.append(f"│ 💀 消灭所需次数 : {shots} 发")
        # 额外信息：溢出伤害
        overkill = actual_damage * shots - target_hp
        lines.append(f"│ 📊 过量伤害    : {overkill:.1f}（最后一发溢出）")

    lines.append("└──────────────────────────────────────────")
    lines.append("")
    return "\n".join(lines)


# ─── 交互模式 ─────────────────────────────────────────────


def interactive_mode():
    """交互式输入模式"""
    print()
    print("╔══════════════════════════════════════════════╗")
    print("║   🎯 断箭 (Broken Arrow) 载具伤害计算器    ║")
    print("║      版本 1.0  |  支持动能弹 & 化学能弹     ║")
    print("╚══════════════════════════════════════════════╝")
    print()
    print("请依次输入以下参数（直接回车使用默认值）：")
    print()

    while True:
        try:
            # 弹药类型
            print("弹药类型：")
            print("  [1] 动能弹 (APFSDS / AP 等)")
            print("  [2] 化学能弹 (HEAT / HE / 反坦克导弹 等)")
            choice = input("请选择 (1/2): ").strip()

            if choice == "1":
                ammo_type = "kinetic"
                type_label = "动能弹"
            elif choice == "2":
                ammo_type = "heat"
                type_label = "化学能弹"
            else:
                print("⚠️ 输入无效，请输入 1 或 2\n")
                continue

            # 穿甲深度
            pen_str = input(f"请输入{type_label}穿甲/破甲深度 (默认 800): ").strip()
            penetration = float(pen_str) if pen_str else 800.0

            # 单发伤害
            dmg_str = input("请输入弹药单发伤害 (默认 8): ").strip()
            base_damage = float(dmg_str) if dmg_str else 8.0

            # 目标装甲
            armor_str = input("请输入目标装甲抗穿/抗破值 (默认 800): ").strip()
            armor = float(armor_str) if armor_str else 800.0

            # 目标血量
            hp_str = input("请输入目标血量 (默认 16): ").strip()
            target_hp = float(hp_str) if hp_str else 16.0

            # 输入验证
            if penetration < 0 or base_damage < 0 or armor < 0 or target_hp <= 0:
                print("⚠️ 数值不能为负数，且血量必须大于 0\n")
                continue

            break

        except ValueError:
            print("⚠️ 请输入有效数字\n")
            continue
        except (EOFError, KeyboardInterrupt):
            print("\n\n已取消。")
            sys.exit(0)

    # 计算
    if ammo_type == "kinetic":
        actual_damage, mult, desc = calc_kinetic(penetration, armor, base_damage)
    else:
        actual_damage, mult, desc = calc_heat(penetration, armor, base_damage)

    # 输出
    print(format_result(ammo_type, penetration, base_damage, armor, target_hp, actual_damage, mult, desc))

    # 对比模式：展示另一种弹药的表现
    print("─── 对比：如果使用另一种弹药类型 ───")
    if ammo_type == "kinetic":
        alt_damage, alt_mult, alt_desc = calc_heat(penetration, armor, base_damage)
        alt_type = "heat"
    else:
        alt_damage, alt_mult, alt_desc = calc_kinetic(penetration, armor, base_damage)
        alt_type = "kinetic"

    alt_shots = calc_shots_to_kill(alt_damage, target_hp)
    alt_label = "化学能弹" if alt_type == "heat" else "动能弹"
    if alt_shots == float("inf"):
        print(f"  {alt_label}: 单发 {alt_damage:.1f} 伤害 → ⛔ 无法消灭")
    else:
        print(f"  {alt_label}: 单发 {alt_damage:.1f} 伤害 → 💀 需 {alt_shots} 发消灭")
    print()


# ─── 命令行模式 ─────────────────────────────────────────────


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="断箭 (Broken Arrow) 载具伤害计算器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py -t kinetic -p 850 -d 8 -a 800 --hp 18
  python main.py -t heat -p 900 -d 25 -a 1100 --hp 16
  python main.py  (无参数启动交互模式)
        """,
    )
    parser.add_argument(
        "-t", "--type",
        choices=["kinetic", "heat"],
        help="弹药类型: kinetic=动能弹, heat=化学能弹",
    )
    parser.add_argument(
        "-p", "--pen",
        type=float,
        default=800.0,
        help="穿甲/破甲深度 (默认: 800)",
    )
    parser.add_argument(
        "-d", "--dmg",
        type=float,
        default=8.0,
        help="弹药单发伤害 (默认: 8)",
    )
    parser.add_argument(
        "-a", "--armor",
        type=float,
        default=800.0,
        help="目标装甲抗穿/抗破值 (默认: 800)",
    )
    parser.add_argument(
        "--hp",
        type=float,
        default=16.0,
        help="目标血量 (默认: 16)",
    )
    return parser.parse_args()


def run_cli(args):
    """命令行模式"""
    if args.type is None:
        print("错误：命令行模式需要指定 --type (kinetic/heat)")
        print("或直接运行 python main.py 进入交互模式")
        sys.exit(1)

    if args.armor < 0 or args.pen < 0 or args.dmg < 0 or args.hp <= 0:
        print("错误：数值不能为负数，且血量必须大于 0")
        sys.exit(1)

    ammo_type = args.type
    penetration = args.pen
    base_damage = args.dmg
    armor = args.armor
    target_hp = args.hp

    if ammo_type == "kinetic":
        actual_damage, mult, desc = calc_kinetic(penetration, armor, base_damage)
    else:
        actual_damage, mult, desc = calc_heat(penetration, armor, base_damage)

    print(format_result(ammo_type, penetration, base_damage, armor, target_hp, actual_damage, mult, desc))


# ─── 入口 ───────────────────────────────────────────────────


def main():
    if len(sys.argv) > 1:
        # 有命令行参数 → 命令行模式
        args = parse_args()
        run_cli(args)
    else:
        # 无参数 → 交互模式
        interactive_mode()


if __name__ == "__main__":
    main()

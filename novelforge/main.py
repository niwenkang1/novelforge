import os
import sys
import argparse
from dotenv import load_dotenv
from agents import NovelOrchestrator
from utils import print_agent_step

def save_novel(result: dict, output_file: str = "novel_output.txt"):
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(f"创意来源：{result['idea']}\n")
        f.write("\n" + "="*50 + " 大纲 " + "="*50 + "\n")
        outline = result['plan'].get('outline', {})
        f.write(f"梗概：{outline.get('synopsis','')}\n")
        f.write("\n人物表：\n")
        for ch in outline.get('characters', []):
            f.write(f"  - {ch.get('name','')}: {ch.get('desc','')}\n")
        f.write("\n" + "="*50 + " 正文 " + "="*50 + "\n")
        f.write(result['full_novel'])
    print(f"\n✅ 小说已保存至 {output_file}")

def main():
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        print("❌ 请先在 .env 文件中设置 OPENAI_API_KEY")
        sys.exit(1)
    
    parser = argparse.ArgumentParser(description="NovelForge - 多 Agent 小说创作")
    parser.add_argument("--idea", type=str, help="创意描述，例如：一个程序员获得了与未来自己通话的能力")
    args = parser.parse_args()
    
    if args.idea:
        idea = args.idea
    else:
        idea = input("请输入你的小说创意：").strip()
        if not idea:
            print("创意不能为空")
            sys.exit(1)
    
    orchestrator = NovelOrchestrator()
    result = orchestrator.create_novel(idea)
    save_novel(result)
    
    # 打印末尾示例
    print("\n" + "="*50)
    print("📄 生成示例（第一章结尾部分）：")
    first_chapter = result['chapters'][0]['final'] if result['chapters'] else ""
    print(first_chapter[-200:])
    print("\n🎉 创作完成！更多内容请查看 novel_output.txt")

if __name__ == "__main__":
    main()
import os
from openai import OpenAI
from typing import Dict, List
from utils import safe_json_parse, print_agent_step

class BaseAgent:
    def __init__(self, name: str, system_prompt: str):
        self.name = name
        self.system_prompt = system_prompt
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
    
    def call_llm(self, user_message: str, temperature: float = 0.7) -> str:
        response = self.client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_message}
            ],
            temperature=temperature,
        )
        return response.choices[0].message.content

class PlannerAgent(BaseAgent):
    """长链推理：创意解构 → 结构化大纲"""
    def __init__(self):
        super().__init__(
            name="Planner",
            system_prompt="""你是一位资深小说规划师。你的任务分两步：
1. 从用户给定的创意中提取：核心角色（姓名、性格、目标）、核心冲突、故事背景、主题。
2. 基于提取的元素，生成一个完整的小说大纲，包括：
   - 人物表（每个角色一句话简介）
   - 故事梗概（150字）
   - 分章大纲（每章标题 + 2-3句内容摘要，共4章）
输出格式必须是严格的JSON，如下所示：
{
  "extracted_elements": { "characters": [...], "conflict": "...", "setting": "...", "theme": "..." },
  "outline": {
    "characters": [{"name": "...", "desc": "..."}],
    "synopsis": "...",
    "chapters": [{"title": "...", "summary": "..."}]
  }
}
"""
        )
    
    def plan(self, idea: str) -> Dict:
        print_agent_step(self.name, "开始长链推理：创意解构 → 大纲生成")
        result_text = self.call_llm(f"创意：{idea}", temperature=0.6)
        data = safe_json_parse(result_text)
        # 兼容纯文本返回（非JSON）时的备用逻辑
        if not data:
            # 简单重试或构造默认结构
            data = {
                "extracted_elements": {"characters": [], "conflict": "", "setting": "", "theme": ""},
                "outline": {"characters": [], "synopsis": result_text[:300], "chapters": []}
            }
        print_agent_step(self.name, "完成推理", f"共 {len(data.get('outline',{}).get('chapters',[]))} 章")
        return data

class WriterAgent(BaseAgent):
    """初稿写作 + 根据批评意见重写"""
    def __init__(self):
        super().__init__(
            name="Writer",
            system_prompt="""你是小说作家，擅长根据大纲写出生动、连贯的章节正文。
语言流畅，适当描写对话与心理活动。每章正文约300-500字。
如果收到“批评意见”，请根据意见修改初稿，输出修改后的完整章节。
只输出正文，不要加额外注释。"""
        )
    
    def write_chapter(self, chapter_title: str, chapter_summary: str, outline_context: str, previous_chapters: str = "") -> str:
        prompt = f"""大纲信息：
{outline_context}

已有前文（摘要）：
{previous_chapters[:500]}

当前章节标题：{chapter_title}
章节摘要：{chapter_summary}

请写出本章正文。"""
        return self.call_llm(prompt, temperature=0.8)
    
    def rewrite_chapter(self, original_text: str, criticism: str) -> str:
        prompt = f"""原始章节：
{original_text}

批评和建议：
{criticism}

请根据上述意见修改本公众号，输出修改后的完整章节。"""
        return self.call_llm(prompt, temperature=0.7)

class CriticAgent(BaseAgent):
    """审查章节，提出修改建议"""
    def __init__(self):
        super().__init__(
            name="Critic",
            system_prompt="""你是一位严格但公正的文学编辑。读完整章后，给出三条具体、可操作的修改建议。
关注：人物行为是否一致、对话是否自然、节奏是否拖沓、是否有逻辑漏洞。
输出格式：“1. ... 2. ... 3. ...” 不要输出其他废话。"""
        )
    
    def critique(self, chapter_text: str) -> str:
        return self.call_llm(f"请审查以下章节并给出三条修改建议：\n{chapter_text}", temperature=0.5)

class NovelOrchestrator:
    """协调多 Agent 完成整个小说创作"""
    def __init__(self):
        self.planner = PlannerAgent()
        self.writer = WriterAgent()
        self.critic = CriticAgent()
        self.max_chapters = 2   # 可调，为避免申请时 token 消耗过大，设为 2 章；展示效果足够
    
    def create_novel(self, idea: str) -> Dict:
        print("\n" + "="*50)
        print(f"🚀 开始创作：{idea[:60]}")
        print("="*50)
        
        # 1. Planner: 长链推理生成大纲
        plan_data = self.planner.plan(idea)
        outline = plan_data.get("outline", {})
        chapters = outline.get("chapters", [])[:self.max_chapters]
        if not chapters:
            # 若无章节，生成一个占位
            chapters = [{"title": "第一章 开端", "summary": "故事从这里开始。"}]
        
        # 准备上下文
        outline_text = f"故事梗概：{outline.get('synopsis','')}\n人物：{outline.get('characters',[])}"
        
        # 2. 多 Agent 协作写作每章（Writer + Critic 迭代）
        full_text = ""
        chapter_results = []
        
        for idx, ch in enumerate(chapters, 1):
            print(f"\n📖 处理第 {idx} 章：{ch.get('title', '未命名')}")
            
            # 初稿
            draft = self.writer.write_chapter(
                ch.get("title", ""), 
                ch.get("summary", ""),
                outline_text,
                full_text[-1000:]  # 只给最近内容保持上下文
            )
            print_agent_step("Writer", "初稿完成", f"{len(draft)} 字符")
            
            # Critic 建议
            criticism = self.critic.critique(draft)
            print_agent_step("Critic", "给出修改建议", criticism[:80])
            
            # Writer 重写
            final_chapter = self.writer.rewrite_chapter(draft, criticism)
            print_agent_step("Writer", "终稿完成", f"{len(final_chapter)} 字符")
            
            chapter_results.append({
                "title": ch.get("title"),
                "summary": ch.get("summary"),
                "draft": draft,
                "criticism": criticism,
                "final": final_chapter
            })
            full_text += f"\n\n【第{idx}章 {ch.get('title')}】\n{final_chapter}\n"
        
        return {
            "idea": idea,
            "plan": plan_data,
            "chapters": chapter_results,
            "full_novel": full_text
        }
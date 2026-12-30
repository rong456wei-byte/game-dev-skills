using System;
using System.Collections.Generic;

namespace GuideAudit
{
    public enum Scenario { Clean, BrokenHint37, Shortage86, Duplicate143, SlowFeedback157, AllFaults }
    // 200 个虚构任务。每个任务的正常流程是取得资源、交付、领取回执。
    // 故障和延迟只在本地模型中生效。真实项目应替换整个 IGuideGame 实现。
    public sealed class DemoGame : IGuideGame
    {
        readonly Scenario scenario;
        readonly string[] ids=new string[200];
        readonly List<string> saved=new List<string>();
        int phase,coins,emptyClicks;
        bool help,loading;
        string error;
        public DemoGame(Scenario scenario)
        {
            this.scenario=scenario;
            for(int i=0;i<200;i++)ids[i]="Q"+(i+1).ToString("000");
        }
        public string[] ExpectedIds { get {return ids;} }
        public void BeginFreshRun(int seed)
        {
            saved.Clear();phase=coins=emptyClicks=0;help=false;loading=false;error="";
        }
        int Number { get {return saved.Count+1;} }
        bool Fault(Scenario s) {return scenario==s||scenario==Scenario.AllFaults;}
        int Price {get{return 2+(Number%3);}}
        public ScreenInfo Observe()
        {
            if(loading){loading=false;return new ScreenInfo{Page="加载",Busy=true};}
            if(saved.Count==200)return new ScreenInfo{Page="完成"};
            if(help)return new ScreenInfo{Page="说明",Hint="关闭",Clickable=new[]{"关闭"}};
            string hint=phase==0?"采集":phase==1?"交付":"领取";
            bool shortfall=phase==1 && coins<Price;
            if(Number==37&&phase==0&&Fault(Scenario.BrokenHint37))hint="仓库";
            return new ScreenInfo{Page="任务面板",Label=ids[saved.Count]+" 库存 "+coins+" 需要 "+Price,
                Hint=hint,Clickable=shortfall?new[]{"帮助"}:new[]{phase==0?"采集":phase==1?"交付":"领取","帮助"}};
        }
        public Evidence ReadEvidence()
        {
            return new Evidence{Confirmed=saved,Detail="库存="+coins+" 阶段="+phase,RuleError=error};
        }
        public bool Tap(string key)
        {
            if(help){if(key!="关闭")return false;help=false;return true;}
            if(key=="帮助"){help=true;return true;}
            if(phase==0 && key=="采集")
            {
                coins=Price-((Number==86&&Fault(Scenario.Shortage86))?1:0);
                phase=1;return true;
            }
            if(phase==1 && key=="交付" && coins>=Price)
            {
                if(Number==157&&Fault(Scenario.SlowFeedback157)&&++emptyClicks<=4)return true;
                coins-=Price;phase=2;return true;
            }
            if(phase==2 && key=="领取")
            {
                string id=ids[saved.Count];
                saved.Add(id);
                if(id=="Q143"&&Fault(Scenario.Duplicate143))
                {
                    saved.Add(id);
                    error="Q143 出现两笔完成回执";
                }
                phase=0;emptyClicks=0;loading=true;return true;
            }
            return false;
        }
    }
}

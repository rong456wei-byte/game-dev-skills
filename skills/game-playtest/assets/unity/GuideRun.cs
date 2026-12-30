using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace GuideAudit
{
    // 决策只拿到屏幕信息，不读任务答案、资源底表或完成回执。
    public sealed class ScreenInfo
    {
        public string Page = "", Hint = "", Label = "";
        public string[] Clickable = new string[0];
        public bool Busy;
    }
    // 独立核对已完成且已持久化的任务记录。按生效顺序填写，不用“当前最大任务号”代替。
    public sealed class Evidence
    {
        public IList<string> Confirmed = new string[0];
        public string Detail = "", RuleError = "";
    }
    public interface IGuideGame
    {
        string[] ExpectedIds { get; }
        void BeginFreshRun(int seed);
        ScreenInfo Observe();
        Evidence ReadEvidence();
        bool Tap(string visibleKey);
    }
    public enum Style { Follow, Explore, Retry }
    public sealed class Limits
    {
        public int Goal = 200, MissingSamples = 6, MaxTaskActions = 18, RepeatWarning = 4;
        public double LoadSeconds = 30, TaskSeconds = 90, RunSeconds = 7200;
    }

    public sealed class Run : IDisposable
    {
        public string Result { get; private set; }
        public string Reason { get; private set; }
        public int Count { get; private set; }
        public int Clicks { get; private set; }
        public int Risks { get; private set; }
        public int FirstRisk { get; private set; }
        public string NextId { get { return Count<limits.Goal ? ids[Count] : "-"; } }
        public bool Finished { get { return Result!=null; } }
        public readonly Style Bot;
        public readonly int Seed;
        readonly IGuideGame game;
        readonly Limits limits;
        readonly string[] ids;
        readonly StreamWriter log;
        uint random;
        int missing, actions, repeated, step;
        double started, changed, busyStart=-1, last;
        string prev="", lastClick="", page="", hint="", info="", visible="", label="";
        bool warned;

        public Run(IGuideGame game, Style bot, int seed, string csvPath, double now, Limits custom=null)
        {
            this.game=game;
            Bot=bot;
            Seed=seed;
            random=unchecked((uint)seed);
            limits=custom??new Limits();
            ids=(string[])game.ExpectedIds.Clone();
            if(limits.Goal<=0||ids.Length<limits.Goal) throw new ArgumentException("任务清单不足");
            var set=new HashSet<string>();
            for(int i=0;i<limits.Goal;i++)
                if(String.IsNullOrWhiteSpace(ids[i])||!set.Add(ids[i])) throw new ArgumentException("任务清单为空或重复");
            started=changed=last=now;
            log=new StreamWriter(csvPath,false,new UTF8Encoding(true));
            log.WriteLine("step,seconds,bot,seed,confirmed,nextId,page,hint,label,clickable,action,audit,event");
            try {game.BeginFreshRun(seed);}
            catch(Exception e){Stop("HARNESS","初始化失败 "+e.Message);}
        }
        public static string Csv(string s)
        {
            s=(s??"").Replace("\r"," ").Replace("\n"," ");
            if(s.Length>0 && "=+-@\t".IndexOf(s[0])>=0) s="'"+s;
            return "\""+s.Replace("\"","\"\"")+"\"";
        }
        void Write(string action,string what)
        {
            log.WriteLine(String.Join(",",new string[]{step.ToString(),(last-started).ToString("F2",System.Globalization.CultureInfo.InvariantCulture),
                Bot.ToString(),Seed.ToString(),Count.ToString(),Csv(NextId),Csv(page),Csv(hint),Csv(label),Csv(visible),Csv(action),Csv(info),Csv(what)}));
            if(step%20==0)log.Flush();
        }
        public void Stop(string code,string why)
        {
            if(Finished)return;
            Result=code; Reason=why;
            Write("",code+" "+why);
            log.Flush();
        }
        public void Dispose()
        {
            if(!Finished)Stop("ABORTED","运行中止");
            log.Dispose();
        }
        int Draw(int n)
        {
            random=unchecked(1664525u*random+1013904223u);
            return (int)((random>>8)%(uint)n);
        }
        string Choose(ScreenInfo s)
        {
            string[] keys=s.Clickable;
            if(Bot==Style.Explore && keys.Length>0 && (String.IsNullOrEmpty(s.Hint)||Draw(100)<20))
                return keys[Draw(keys.Length)];
            if(Bot==Style.Retry && lastClick!="" && Array.IndexOf(keys,lastClick)>=0 && Draw(100)<35)
                return lastClick;
            return !String.IsNullOrEmpty(s.Hint) && Array.IndexOf(keys,s.Hint)>=0 ? s.Hint : "";
        }
        // 每个采样周期调用一次。使用真实时间或演示时钟，超时只说明需排查。
        public void Tick(double now)
        {
            if(Finished)return;
            try {Sample(now);}
            catch(Exception e){Stop("HARNESS",e.GetType().Name+" "+e.Message);}
        }
        void Sample(double now)
        {
            if(now<last)throw new ArgumentException("时钟回退");
            last=now;step++;
            if(now-started>limits.RunSeconds){Stop("RUN_LIMIT","整局超时");return;}
            var s=game.Observe();
            if(s==null)throw new Exception("未取得界面信息，加载中应返回 Busy");
            page=s.Page;hint=s.Hint;label=s.Label;
            visible=String.Join("|",s.Clickable);
            info="";
            if(s.Busy)
            {
                if(busyStart<0)busyStart=now;
                Write("","WAIT");
                if(now-busyStart>=limits.LoadSeconds)Stop("LOAD_TIMEOUT","持续加载，需复核网络或脚本");
                else if(now-changed>=limits.TaskSeconds)Stop("TASK_TIMEOUT","任务等待超时");
                return;
            }
            busyStart=-1;
            var e=game.ReadEvidence();
            info=e.Detail;
            if(!String.IsNullOrEmpty(e.RuleError)){Stop("RULE",e.RuleError);return;}
            var actual=e.Confirmed;
            if(step==1 && actual.Count>0 || Count==0 && Clicks==0 && actual.Count>0)
            {Stop("HARNESS","初始账号已有进度，请核实重置");return;}
            if(actual.Count<Count){Stop("PROGRESS_MISMATCH","已确认记录减少");return;}
            for(int i=0;i<Math.Min(actual.Count,limits.Goal);i++)
                if(actual[i]!=ids[i]){Stop("PROGRESS_MISMATCH","顺序不符，序号 "+(i+1)+"，应为 "+ids[i]+"，实为 "+actual[i]);return;}
            if(actual.Count>Count)
            {
                Count=Math.Min(actual.Count,limits.Goal);changed=now;
                actions=missing=repeated=0;warned=false;prev=lastClick="";
                Write("","CONFIRMED");
                if(Count==limits.Goal){Stop("PASS","清单全部确认");return;}
            }
            if(now-changed>=limits.TaskSeconds){Stop("TASK_TIMEOUT","单任务超时，检查等待与引导");return;}
            if(actions>=limits.MaxTaskActions){Stop("ACTION_LIMIT","单任务动作超限，需人工复核");return;}
            string key=Choose(s);
            if(key=="")
            {
                missing++;
                Write("","NO_ACTION");
                if(missing>=limits.MissingSamples)
                    Stop(String.IsNullOrEmpty(hint)?"NO_HINT":"TARGET_UNAVAILABLE","连续多次没有可执行的引导动作");
                return;
            }
            missing=0;
            string signature=page+"|"+hint+"|"+label+"|"+key;
            repeated=signature==prev?repeated+1:1;
            prev=signature;
            if(repeated>=limits.RepeatWarning&&!warned)
            {
                warned=true;Risks++;
                if(FirstRisk==0)FirstRisk=Count+1;
                Write(key,"RISK 相同界面重复操作，需复核");
            }
            actions++;Clicks++;
            Write(key,"TAP");
            if(!game.Tap(key)){Stop("INPUT_UNCONFIRMED","点击未送达，先查控件与输入脚本");return;}
            lastClick=key;
        }
    }
}

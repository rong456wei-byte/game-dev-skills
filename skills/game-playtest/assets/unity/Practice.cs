#if !UNITY_5_3_OR_NEWER
using System;
using System.IO;
using System.Text;
using GuideAudit;

class GuidePractice
{
    static int Main(string[] args)
    {
        int runs=3;
        if(args.Length>0&&(!Int32.TryParse(args[0],out runs)||runs<1||runs>100))
        {Console.WriteLine("每场景局数范围 1 到 100");return 2;}
        string root=Path.Combine(Environment.CurrentDirectory,"引导结果",DateTime.Now.ToString("yyyyMMdd-HHmmss-fff"));
        Directory.CreateDirectory(root);
        int bad=0;
        using(var summary=new StreamWriter(Path.Combine(root,"汇总.csv"),false,new UTF8Encoding(true)))
        {
            summary.WriteLine("scenario,bot,seed,confirmed,nextId,result,clicks,risks,firstRisk,reason,trace");
            foreach(Scenario scenario in Enum.GetValues(typeof(Scenario)))
            {
                int pass=0;
                for(int i=0;i<runs;i++)
                {
                    int seed=42+i;
                    Style style=(Style)(i%3);
                    string trace=scenario+"-"+style+"-"+seed+".csv";
                    using(var run=new Run(new DemoGame(scenario),style,seed,Path.Combine(root,trace),0))
                    {
                        for(int t=0;!run.Finished;t++)run.Tick(t*0.5);
                        if(run.Result=="PASS")pass++;
                        summary.WriteLine(String.Join(",",new string[]{scenario.ToString(),style.ToString(),seed.ToString(),
                            run.Count.ToString(),run.NextId,run.Result,run.Clicks.ToString(),run.Risks.ToString(),
                            run.FirstRisk.ToString(),Run.Csv(run.Reason),trace}));
                        if(style==Style.Follow)
                        {
                            if(!Expected(scenario,run))bad++;
                            if(i==0)Console.WriteLine("{0,-19} {1,3}/200  {2,-20} risk={3}",scenario,run.Count,run.Result,run.FirstRisk);
                        }
                    }
                }
                Console.WriteLine("  all profiles: "+pass+"/"+runs+" passed");
            }
        }
        Console.WriteLine("Output: "+root);
        return bad==0?0:1;
    }
    static bool Expected(Scenario s,Run r)
    {
        switch(s){
            case Scenario.Clean:return r.Count==200&&r.Result=="PASS"&&r.Risks==0&&r.Clicks==600;
            case Scenario.AllFaults:
            case Scenario.BrokenHint37:return r.Count==36&&r.Result=="TARGET_UNAVAILABLE";
            case Scenario.Shortage86:return r.Count==85&&r.Result=="TARGET_UNAVAILABLE";
            case Scenario.Duplicate143:return r.Count==142&&r.Result=="RULE";
            case Scenario.SlowFeedback157:return r.Count==200&&r.Result=="PASS"&&r.FirstRisk==157;
            default:return false;
        }
    }
}
#endif

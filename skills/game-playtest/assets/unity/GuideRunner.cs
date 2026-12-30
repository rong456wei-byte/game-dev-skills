#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace GuideAudit
{
    // 只建议挂在独立 QA 场景或开发构建的持久测试对象。打开开关后才会开始。
    public sealed class GuideRunner : MonoBehaviour
    {
        public bool runOnStart=false;
        public bool useDemo=true;
        public Scenario demoScenario=Scenario.Clean;
        public MonoBehaviour gameAdapter;
        public Style style=Style.Follow;
        public int firstSeed=42;
        [Min(1)] public int goal=200;
        [Range(1,100)] public int runs=1;
        [Range(0.05f,5f)] public float secondsPerTick=0.5f;
        public string buildAndConfig="demo-v1";
        public int missingSamples=6, maxTaskActions=18;
        public float taskSeconds=90, loadSeconds=30, runSeconds=7200;
        Run active;
        IEnumerator Start()
        {
            if(!runOnStart)yield break;
            if(!useDemo && !(gameAdapter is IGuideGame))
            {Debug.LogError("请绑定 IGuideGame 测试适配器");yield break;}
            string root=Path.Combine(Application.persistentDataPath,"GuideAudit",DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fff")+"-"+GetInstanceID());
            Directory.CreateDirectory(root);
            Debug.Log("GuideAudit output: "+root);
            string summary=Path.Combine(root,"summary.csv");
            File.WriteAllText(summary,"version,mode,goal,bot,seed,confirmed,nextId,result,clicks,risks,firstRisk,reason,trace\n",new System.Text.UTF8Encoding(true));
            for(int i=0;i<runs;i++)
            {
                IGuideGame game=useDemo?(IGuideGame)new DemoGame(demoScenario):(IGuideGame)gameAdapter;
                int seed=firstSeed+i;
                string trace="run-"+seed+".csv";
                var limits=new Limits{Goal=goal,MissingSamples=missingSamples,MaxTaskActions=maxTaskActions,LoadSeconds=loadSeconds,TaskSeconds=taskSeconds,RunSeconds=runSeconds};
                if(goal<1||game.ExpectedIds==null||game.ExpectedIds.Length<goal)
                {Debug.LogError("GuideAudit 目标数量与测试清单不匹配");yield break;}
                active=new Run(game,style,seed,Path.Combine(root,trace),Time.realtimeSinceStartup,limits);
                while(!active.Finished)
                {
                    active.Tick(Time.realtimeSinceStartup);
                    if(!active.Finished)yield return new WaitForSecondsRealtime(secondsPerTick);
                }
                Run r=active;
                string row=String.Join(",",new string[]{Run.Csv(buildAndConfig),useDemo?demoScenario.ToString():"adapter",goal.ToString(),style.ToString(),seed.ToString(),
                    r.Count.ToString(),r.NextId,r.Result,r.Clicks.ToString(),r.Risks.ToString(),r.FirstRisk.ToString(),Run.Csv(r.Reason),trace});
                File.AppendAllText(summary,row+"\n",System.Text.Encoding.UTF8);
                Debug.Log("GuideAudit "+row);
                r.Dispose();active=null;
                if(!useDemo && r.Result!="PASS")
                {
                    ScreenCapture.CaptureScreenshot(Path.Combine(root,"stop-"+seed+".png"));
                    yield return new WaitForEndOfFrame();
                }
                if(r.Result=="HARNESS")yield break;
                yield return new WaitForSecondsRealtime(1f);
            }
        }
        void OnDestroy(){if(active!=null){active.Dispose();active=null;}}
    }
}
#endif

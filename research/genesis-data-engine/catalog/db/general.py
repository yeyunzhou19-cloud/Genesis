"""CPU-only curriculum. No evaluation answers or external data used for generation."""
from pathlib import Path
from itertools import permutations, accumulate
import json, math

HERE=Path(__file__).resolve().parent


def generate():
    out=[]
    def emit(skill,group,prompt,expected,computed=None,rubric=None):
        if computed is not None and str(expected)!=str(computed):
            raise ValueError((group,expected,computed))
        out.append(dict(skill=skill,group=group,prompt=prompt,example=str(expected),
                        criterion=rubric or '严格按题面输出，核对完整答案及格式',
                        verification='editorial' if computed is None else 'key_and_computation'))
    for values,key in [('莲松莲竹','莲/松/竹'),('云云云','云'),('蓝白黑白蓝','蓝/白/黑'),('东南西北','东/南/西/北'),('木水木火水土','木/水/火/土')]:
        emit('指令','first',f'印章从左到右是「{values}」。每个字只保留第一次，按原顺序用 / 分隔，不加空格或其他字符。',key,'/'.join(dict.fromkeys(values)))
    for x,key in [('石桥','桥石'),('青禾路','路禾青'),('回文回','回文回'),('木2A','A2木'),('T09号','号90T')]:
        emit('指令','reverse',f'把标签「{x}」按单个字符倒序抄写，保留大小写，只给标签内容。',key,x[::-1])
    for v,key in [('9,2,2,6','2;6'),('8,4,5','4;8'),('3,9,7','空'),('0,0,3','0'),('12,4,8,2','2;4;8;12')]:
        emit('指令','filter',f'仪表记录为 {v}。把偶数去重后升序输出，用英文分号隔开。没有偶数只写空。不要解释。',key,';'.join(map(str,sorted({int(x) for x in v.split(',') if int(x)%2==0}))) or '空')
    for x,key in [(4,'A-004'),(70,'A-070'),(108,'A-108'),(0,'A-000'),(901,'A-901')]:
        emit('指令','badge',f'展签的序号是 {x}。输出前缀 A- 和三位十进制序号，左侧缺位补零。只写完整编号。',key,'A-'+str(x).zfill(3))
    for p,key in [('林海月','海'),('海月林','月'),('月林海','林'),('林月海','月'),('海林月','林')]:
        a,b,c=p
        order=[r for r in permutations('林海月') if r.index(b)<r.index(c) and r.index(a)<r.index(b)]
        emit('推理','rank',f'三人跑步没有并列。{b}比{c}先到，{a}比{b}先到。写出第二名和完整到达顺序，格式为“人名｜顺序”，顺序用三个字连写。',key+'｜'+p,order[0][1]+'｜'+''.join(order[0]))
    for n,a,b,key in [(20,12,14,6),(30,8,13,0),(18,18,4,4),(24,11,13,0),(40,25,29,14)]:
        possible=[i for i in range(min(a,b)+1) if a+b-i<=n]
        emit('推理','overlap',f'社团有{n}人，{a}人会画画，{b}人会摄影。有人可能两样都不会。至少多少人两样都会？只给整数。',key,min(possible))
    for n,m,key in [(11,4,3),(20,5,4),(1,9,1),(37,6,7),(80,9,9)]:
        emit('推理','waves',f'有{n}份录音要转写，{m}个工位同时开始，每个工位每轮只处理一份。完成全部录音至少用几轮？只写轮数。',key,math.ceil(n/m))
    for x,y,key in [(3,5,15),(4,6,12),(6,9,18),(8,4,8),(7,7,7)]:
        emit('推理','cycles',f'两盏灯此刻同时闪亮，以后分别每{x}秒和每{y}秒闪一次。下一次同时闪亮在多少秒后？只写数字。',key,math.lcm(x,y))
    for a,b,c,key in [(2,4,3,7),(6,3,1,7),(3,3,4,7),(8,2,5,13),(1,7,2,9)]:
        emit('规划','parallel',f'音轨处理需{a}分钟，字幕校订需{b}分钟，由两人同时开始。两项都完成才能做{c}分钟的合成。最早几分钟后交付？只写整数。',key,next(i for i in range(50) if i-c>=a and i-c>=b))
    for p,key in [('裁缝洗烫','裁缝洗烫'),('洗裁缝烫','洗裁缝烫'),('裁洗烫缝','裁洗烫缝'),('烫洗裁缝','烫洗裁缝'),('洗烫裁缝','洗烫裁缝')]:
        a,b,c,d=p
        sols=[''.join(r) for r in permutations(p) if r.index(b)<r.index(c) and r.index(c)<r.index(d) and r.index(a)<r.index(b)]
        emit('规划','chain',f'四张工序卡各用一次，只按卡片规则排程。{c}须早于{d}，{b}须早于{c}，{a}须早于{b}。按执行顺序只写四个字。',key,sols[0])
    for t,n,key in [(60,3,'可行'),(59,3,'超时'),(96,5,'可行'),(20,1,'超时'),(75,4,'超时')]:
        emit('规划','deadline',f'印刷机预热6分钟，之后连续印{n}批，每批18分钟。离收工还剩{t}分钟，恰好按时也算完成。只回可行或超时。',key,'可行' if 6+18*n<=t else '超时')
    for v,key in [('3,4,5',2),('4,1,5',3),('11,1,2',0),('6,5,1',1),('8,1,1,1',3)]:
        emit('规划','prefix',f'剩余10分钟，按顺序做时长依次为{v}分钟的任务。不能跳过或拆分，最多完整做完几项？只写数字。',key,sum(x<=10 for x in accumulate(map(int,v.split(',')))))
    for x,y,z,key in [(17,4,20,'21'),(9,6,15,'正确'),(8,7,14,'15'),(12,9,21,'正确'),(29,4,34,'33')]:
        emit('纠错','inventory',f'底单有白瓷杯{x}个、青瓷杯{y}个，汇总表写共{z}个。复核后只输出正确或更正后的总数。',key,'正确' if z==x+y else x+y)
    for a,b,key in [('Q102','Q120','3'),('C5Z9','C5Z9','相同'),('H07B','H07D','4'),('L899','I899','1'),('R0T','ROT','2')]:
        emit('纠错','diff',f'原稿编号 {a}，录入编号 {b}。从左向右按字符比较，只写第一处不同的位置，从1计。完全一致写相同。',key,next((i for i,(x,y) in enumerate(zip(a,b),1) if x!=y),'相同'))
    for seq,key in [('1,2,4,5',3),('2,3,4,5',1),('5,4,1,3',2),('1,3,2,4',5),('5,1,3,2',4)]:
        emit('纠错','missing',f'一册应有第1至5页，扫描日志记录页码 {seq}，顺序可乱。只写漏扫页码。',key,15-sum(map(int,seq.split(','))))
    for v,guess,key in [('2,4,6',4,'正确'),('1,3,8',6,'4'),('0,3,6',4,'3'),('9,6,3',6,'正确'),('30,6,9',12,'15')]:
        n=sum(map(int,v.split(',')))//3
        emit('纠错','mean',f'三天分别借出 {v} 本书，简报称日均{guess}本。复算后只写正确或修正后的日均数。',key,'正确' if n==guess else n)
    for i,line in enumerate((HERE/'writing.txt').read_text().splitlines()):
        skill,q,a,r=line.split('|')
        emit(skill,'writing'+str(i//2),q,a.replace(chr(92)+"n",chr(10)),rubric=r)
    return out

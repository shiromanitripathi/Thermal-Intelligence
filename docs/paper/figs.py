import json, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from sklearn.model_selection import GroupShuffleSplit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import confusion_matrix, f1_score, balanced_accuracy_score, classification_report
from sklearn.utils.class_weight import compute_sample_weight
plt.rcParams.update({'font.family':'serif','font.serif':['Nimbus Roman','Liberation Serif','Times New Roman','DejaVu Serif'],
 'font.size':8,'axes.labelsize':8,'axes.titlesize':8,'legend.fontsize':7,'xtick.labelsize':7,'ytick.labelsize':7,
 'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':200,'savefig.bbox':'tight'})
U='/mnt/user-data/uploads/SIH26162/'
df=pd.read_csv(U+'data/processed/firms_spatial_features.csv')
meta=json.load(open(U+'ml/saved/final_model_metadata.json'))
F=meta['feature_names']
names=['Vegetation/\nagricultural','Industrial\ncandidate','Persistent\nthermal','Other/\nephemeral']
cols=['#7a9e7e','#c0504d','#4f6d9a','#b0b0b0']
y=df.target_multiclass
# ---- stats for tables
st=df.groupby('target_multiclass').agg(cells=('grid_id','count'),obs=('observation_count','median'),act=('active_days','median'),pers=('persistence_days','median'),night=('night_ratio','median'),frp=('mean_frp','median'))
st['share']=st.cells/len(df)*100
st.to_json('stats.json')
# ---- split + HGB repro
g=(np.floor(df.lat_grid/0.1).astype(int).astype(str)+'_'+np.floor(df.lon_grid/0.1).astype(int).astype(str))
print('blocks',g.nunique())
tr,te=next(GroupShuffleSplit(1,test_size=0.2,random_state=42).split(df,y,groups=g))
m=HistGradientBoostingClassifier(max_iter=200,learning_rate=0.08,random_state=42).fit(df.loc[tr,F],y[tr],sample_weight=compute_sample_weight('balanced',y[tr]))
p=m.predict(df.loc[te,F]); cm=confusion_matrix(y[te],p)
rep=classification_report(y[te],p,output_dict=True,digits=4)
json.dump({'cm':cm.tolist(),'rep':rep,'macro':f1_score(y[te],p,average='macro'),'bal':balanced_accuracy_score(y[te],p),'ntr':len(tr),'nte':len(te),
 'te_counts':y[te].value_counts().sort_index().tolist(),'tr_counts':y[tr].value_counts().sort_index().tolist()},open('hgb.json','w'))
# ---- Fig1 flowchart
fig,ax=plt.subplots(figsize=(7.1,2.55)); ax.axis('off'); ax.set_xlim(0,100); ax.set_ylim(0,36)
def box(x,y0,w,h,t,fc,ec='#333',fs=6.6,bold=False):
    ax.add_patch(FancyBboxPatch((x,y0),w,h,boxstyle='round,pad=0.25,rounding_size=1.2',fc=fc,ec=ec,lw=0.8))
    ax.text(x+w/2,y0+h/2,t,ha='center',va='center',fontsize=fs,fontweight='bold' if bold else 'normal')
def arr(x1,y1,x2,y2,ls='-'):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=7,lw=0.8,color='#333',linestyle=ls))
T='#dbe6f3';S='#f3f3f3';O='#fbe9d0'
box(1,22,17,10,'NASA FIRMS\nVIIRS 375 m\n1,739,550 detections',S)
box(1,3,17,10,'OpenStreetMap\nOverpass tiles\n(context only)',S)
box(23,22,17,10,'Aggregate to\n0.01° grid cells\n644,550 cells',T)
box(45,22,17,10,'Features (10)\ncounts, FRP,\nbrightness, confidence',T)
box(67,22,15,10,'XGBoost\n4-class\nclassifier',T,bold=True)
box(85,22,14,10,'FastAPI\n+ PostGIS',O)
box(45,3,17,10,'Weak labels\n(FIRMS rule)\ntraining target only',S)
box(67,3,15,10,'Spatial-block\nsplit 0.10$^\\circ$\n80 / 20',T)
box(85,3,14,10,'React map\ndashboard',O)
arr(18.4,27,22.6,27); arr(40.4,27,44.6,27); arr(62.4,27,66.6,27); arr(82.4,27,84.6,27)
arr(92,21.6,92,13.4); arr(62.4,8,66.6,8); arr(74.5,13.4,74.5,21.6)
arr(18.4,8,22,8,'--'); ax.plot([22,22],[8,20],ls='--',lw=0.8,color='#333'); ax.plot([22,92],[17.5,17.5],ls='--',lw=0.8,color='#333',alpha=0)
ax.text(23,15.2,'shown as evidence,\nnot a model input',fontsize=5.8,style='italic',color='#444')
arr(22,17,22,21.6,'--')
arr(53.5,13.4,53.5,21.6,'--')
ax.text(54.3,16.6,'target',fontsize=5.8,style='italic',color='#444')
ax.text(75.3,16.6,'train / test',fontsize=5.8,style='italic',color='#444')
plt.savefig('fig/fig1_pipeline.pdf'); plt.savefig('fig/fig1_pipeline.png'); plt.close()
# ---- Fig2 class distribution + label space
fig,(a,b)=plt.subplots(1,2,figsize=(7.1,2.5),gridspec_kw={'width_ratios':[1,1.15]})
cnt=y.value_counts().sort_index()
bars=a.bar(range(4),cnt.values,color=cols,edgecolor='#333',lw=0.6); a.set_yscale('log'); a.set_ylim(500,1e6)
a.set_xticks(range(4)); a.set_xticklabels(names,fontsize=6.5); a.set_ylabel('grid cells (log scale)')
for i,v in enumerate(cnt.values): a.text(i,v*1.15,f'{v:,}\n({v/len(df)*100:.2f}%)',ha='center',fontsize=6.3)
a.set_title('(a) Class distribution of 644,550 cells')
s=df.sample(40000,random_state=1)
for k in [3,0,2,1]:
    d=s[s.target_multiclass==k]; b.scatter(d.active_days.clip(upper=100)+np.random.rand(len(d))*0.3,d.night_ratio+np.random.rand(len(d))*0.01,s=2.5,c=cols[k],alpha=0.55,lw=0,label=names[k].replace('\n',' '))
b.set_xscale('log'); b.set_xlabel('active days (log, clipped at 100)'); b.set_ylabel('night ratio'); b.set_title('(b) Label space of sampled cells')
b.legend(markerscale=3,frameon=False,loc='lower right',ncol=1)
plt.tight_layout(); plt.savefig('fig/fig2_classes.pdf'); plt.savefig('fig/fig2_classes.png'); plt.close()
# ---- Fig3 model comparison
mc=meta['model_comparison']; nm=[x['name'].replace('HistGradientBoosting','HistGB').replace('Logistic Regression','Logistic\nRegression').replace('Decision Tree','Decision\nTree').replace('Random Forest','Random\nForest') for x in mc]
fig,ax=plt.subplots(figsize=(3.45,2.5)); xs=np.arange(5); w=0.38
b1=ax.bar(xs-w/2,[x['macro_f1'] for x in mc],w,label='Macro F1',color='#4f6d9a',edgecolor='#333',lw=0.5)
b2=ax.bar(xs+w/2,[x['balanced_accuracy'] for x in mc],w,label='Balanced acc.',color='#c9d6e8',edgecolor='#333',lw=0.5)
for r in list(b1)+list(b2): ax.text(r.get_x()+r.get_width()/2,r.get_height()+0.006,f'{r.get_height():.3f}'[1:],ha='center',fontsize=5.2,rotation=90)
ax.set_xticks(xs); ax.set_xticklabels(nm,fontsize=6); ax.set_ylim(0.6,1.0); ax.set_ylabel('score on held-out spatial blocks'); ax.legend(frameon=False,loc='upper left',ncol=2)
ax.get_xticklabels()[4].set_fontweight('bold')
plt.tight_layout(); plt.savefig('fig/fig3_models.pdf'); plt.savefig('fig/fig3_models.png'); plt.close()
# ---- Fig4 OSM effect
M=['Logistic\nRegression','Decision\nTree','Random\nForest','HistGB','XGBoost']
f=[0.6847,0.7915,0.8250,0.8300,0.8408]; o=[0.6819,0.7796,0.8127,0.8236,0.8346]
fig,ax=plt.subplots(figsize=(3.45,2.5)); xs=np.arange(5)
b1=ax.bar(xs-w/2,f,w,label='FIRMS only',color='#4f6d9a',edgecolor='#333',lw=0.5); b2=ax.bar(xs+w/2,o,w,label='FIRMS + OSM',color='#e0b07a',edgecolor='#333',lw=0.5)
for r in list(b1)+list(b2): ax.text(r.get_x()+r.get_width()/2,r.get_height()+0.006,f'{r.get_height():.3f}'[1:],ha='center',fontsize=5.2,rotation=90)
ax.set_xticks(xs); ax.set_xticklabels(M,fontsize=6); ax.set_ylim(0.6,0.95); ax.set_ylabel('macro F1 (untouched test)'); ax.legend(frameon=False,loc='upper left',ncol=2)
plt.tight_layout(); plt.savefig('fig/fig4_osm.pdf'); plt.savefig('fig/fig4_osm.png'); plt.close()
# ---- Fig5 confusion matrix
cmn=cm/cm.sum(1,keepdims=True)
fig,ax=plt.subplots(figsize=(3.45,2.9)); im=ax.imshow(cmn,cmap='Blues',vmin=0,vmax=1)
lab=['Veg.','Ind.','Pers.','Other']
ax.set_xticks(range(4)); ax.set_xticklabels(lab); ax.set_yticks(range(4)); ax.set_yticklabels(lab); ax.set_xlabel('predicted'); ax.set_ylabel('weak label')
for i in range(4):
    for j in range(4): ax.text(j,i,f'{cmn[i,j]*100:.1f}%\n({cm[i,j]:,})',ha='center',va='center',fontsize=6,color='white' if cmn[i,j]>0.5 else 'black')
for sp in ax.spines.values(): sp.set_visible(True)
plt.tight_layout(); plt.savefig('fig/fig5_confusion.pdf'); plt.savefig('fig/fig5_confusion.png'); plt.close()
# ---- Fig6 geography
fig,ax=plt.subplots(figsize=(3.45,3.5))
s=df.sample(120000,random_state=3); ax.scatter(s.lon_grid,s.lat_grid,s=0.4,c='#d8d8d8',lw=0)
d=df[df.target_multiclass==2]; ax.scatter(d.lon_grid,d.lat_grid,s=3,c='#4f6d9a',lw=0,label=f'Persistent thermal ({len(d):,})')
d=df[df.target_multiclass==1]; ax.scatter(d.lon_grid,d.lat_grid,s=2,c='#c0504d',lw=0,alpha=0.6,label=f'Industrial candidate ({len(d):,})')
ax.set_aspect('equal'); ax.set_xlabel('longitude (°E)'); ax.set_ylabel('latitude (°N)'); ax.legend(frameon=True,loc='upper right',markerscale=3,fontsize=6,framealpha=0.9)
plt.tight_layout(); plt.savefig('fig/fig6_map.pdf'); plt.savefig('fig/fig6_map.png',dpi=250); plt.close()
print(st.round(3).to_string()); print(rep['1'],rep['3']); print(cm)

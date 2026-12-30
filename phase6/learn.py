"""Expanding warm-up, rolling classifiers and recalibration from real earlier forecasts."""
from scipy.special import logit,expit
from scipy.optimize import brentq
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from .signals import eligibility
from .common import np,pd,require

SETS={
    'trend':['ma200','gain63','gain252','dd','slope'],
    'risk':['vol21','vol126','pressure','shock','dd'],
    'breadth':['breadth63','breadth126','gain21','vol63','ma126'],
    'credit':['term','credit','creditMove','gain126','vol63'],
    'mixed':['gain63','ma200','dd','vol21','pressure','breadth126','term','creditMove','vix']}
MAPS=['raw','offset','platt','isotonic']

def calibrate(p,y,test):
    # Blend shrinkage retains some of the underlying probability at sparse extremes.
    a=logit(p)
    b=logit(test)
    intercept=brentq(lambda v:(expit(a+v)-y).sum()+4*v,-20,20)
    lr=LogisticRegression(C=.25,tol=1e-9,max_iter=500).fit(a[:,None],y)
    iso=IsotonicRegression(out_of_bounds='clip').fit(p,y)
    slope=max(.05,lr.coef_[0,0])
    # If the unconstrained slope is negative, refit the intercept at the boundary.
    c=lr.intercept_[0] if slope==lr.coef_[0,0] else brentq(lambda v:(expit(a*slope+v)-y).sum(),-30,30)
    return dict(raw=test,offset=expit(b+intercept),platt=.25*test+.75*expit(c+slope*b),
                isotonic=.5*test+.5*iso.predict(test))

def predict(f,y):
    raw=pd.DataFrame(index=f.index[f.index.year>=1970],columns=list(SETS),dtype=float)
    p=pd.DataFrame(index=f.index[f.index.year>=1980])
    log=[]
    for year in range(1970,2026):
        test=f.index[f.index.year==year]
        cut=f.loc[test,'signal'].min()
        train=eligibility(y,cut,180)
        past=eligibility(y.loc[raw.index],cut,120)
        require(72<=len(train)<=180 and y.loc[train,'known'].max()<cut,'Classifier date')
        if year>=1980:
            require(100<=len(past)<=120 and y.loc[past,'known'].max()<cut,'Calibration date')
            p.loc[test,'frequency']=y.loc[train,'event'].mean()
        log.append(dict(year=year,cutoff=cut,n=len(train),first=str(train[0]),last=str(train[-1]),
            known=y.loc[train,'known'].max(),calibrationN=len(past) if year>=1980 else 0,
            calibrationStart=str(past[0]) if year>=1980 else None,
            calibrationEnd=str(past[-1]) if year>=1980 else None,
            calibrationKnown=y.loc[past,'known'].max() if year>=1980 else None))
        for label,fields in SETS.items():
            a=f.loc[train,fields]
            # An external feed with no historical observations has no fitted effect.
            cols=a.columns[a.nunique()>1]
            med=a[cols].median()
            scaler=StandardScaler().fit(a[cols].fillna(med))
            x=scaler.transform(a[cols].fillna(med))
            xt=scaler.transform(f.loc[test,cols].fillna(med))
            fit=LogisticRegression(C=.05,tol=1e-8,max_iter=500).fit(x,y.loc[train,'event'])
            now=fit.predict_proba(xt)[:,1]
            raw.loc[test,label]=now
            if year>=1980:
                earlier=raw.loc[past,label].to_numpy()
                maps=calibrate(earlier,y.loc[past,'event'].to_numpy(),now)
                for name,v in maps.items():
                    p.loc[test,label+'_'+name]=v
    require(p.shape==(552,21) and np.isfinite(p).all().all() and p.min().min()>0 and p.max().max()<1,'Forecast range')
    return p,raw,pd.DataFrame(log)

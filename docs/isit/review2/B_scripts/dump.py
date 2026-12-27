import sys,numpy as np,json
R="/home/pj9034/aSCED/.claude/worktrees/beam_search/RESULTS/"
src,snr=sys.argv[1],sys.argv[2]
z=np.load(R+f"{src}/dump_fpw1024_snr{snr}.npz"); m=json.loads(str(z["meta"])); c={n:i for i,n in enumerate(m["columns"])}
want=["gframe","frame","stage","round","n_cand","prunes","first_prune","consistent","uid","unsat","disc","pm_tot","pm_ch","bethe_msg","qbeam","run_error","oracle_outcome"]
rows=z["rows"]; keep=[w for w in want if w in c]
np.save(f"d_{src}_{snr}.npy",rows[:,[c[w] for w in keep]]); json.dump(dict(cols=keep,meta={k:v for k,v in m.items() if k!="columns"}),open(f"d_{src}_{snr}.json","w"))
print(src,snr,rows.shape,m["frames"],m["frames_dumped"])

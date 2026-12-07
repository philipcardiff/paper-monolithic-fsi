feel free to push back on any points below.

3.4
"These factors give the solid rows little weight: ..."
A reviewer will rightfully question this - we basically say that we are not properly checking the solid's convergence.
We need to address this. I appreciate that re-running all cases would be expensive, but we should at least re-run some (if not all) to address this point - i beleive this scaling point is fixed in a recent (possibly still open) PR from Sairam so we could use what it proposes - unless there is something better. We are not running many cases at the moment anyway so there should be capacity across the mac studio, xenosim, Sonic and Meluxina. Possibly, we will submit the paper before all cases are re-run (which can still be defensible) but I am sure we will have all re-run before the paper reviews come back.

3.5.2 Solid block for slender solids
i really like this new section - it is insightful in my opinion.
Related to "Korn's inequality", I am wary that many readers/reviewers will not be familar with this and the current text sounds like it is required for the argument but I dont think it is; how about rephrasing as:
"In a slender solid, bending is dominated by rotation of the cross-sections. The associated axial strain is proportional to the change in rotation per unit length multiplied by the distance from the neutral axis. For bending over a length \(L\) in a wall of thickness \(h\), the strain is therefore of order \(h/L\) times the rotation. The vector Laplacian measures the full displacement gradient, including its rotational part, so the ratio of elastic to Laplacian stiffness energy for these modes scales as \((h/L)^2\). The lower bound in the comparison between the two energies thus deteriorates with increasing slenderness, consistent with Korn estimates for thin domains [77, 78]. This mismatch can slow Krylov convergence when stiffness dominates inertia."
or similar?

"Jss is not exactly symmetric ..."
For this sentence to the end of this paragraph (and maybe slightly before): I am not sure this add sufficient value and may just confuse the reader - I would be inclined to remove this and instead just keep this subsection along the lines of a short explanation of when and why our vector laplacian preconditioner fails and note that in such cases the use of a coloured forward differences of the solid residual lets us overcome this issue and note that we demonstrate this in the collapsible channel case, where the tradeoff is the the FD coloured Jacobian has a non-negligible cost so it is only beneficial in cases where the vector Laplacian is particularly poor like this slender bending case. I would likely also remove Fig 3 (or move it to an appendix). I think much of the final paragraph in this susection can also be removed or moved. I would also postpone discussing case-specific results until that case itself (if at all). What do you think?

Fig 4: the legend font size is too small - it should be at least 80% of the size of the main body text.
Double check all other similar figures (and fix if needed).


Table 4:
- this table is good
- Is "O(h) in the wall pressure" correct for steady-state or only for transient? If it is true in general, then this is fine; if not, we should make it clear if the difference is only for transient, for example. Separately, I thought we remove this difference since this is not monolithic vs partitioned specific?


6.3 A three-dimensional experiment: the Hessenthaler flap:
"with the coarse fluid mesh of the solids4foam tutorial (2.3 ×105 cells)"
remember that we should not refer to solids4foam tutorial directly in the paper - instead, describe it in a software agnostic manner which should be easy here.

Fig 28 looks strange since the solid deformation is warped but the fluid's is not; also, it shows a 2D side view of a 3D case. Make this image better, e.g. 3d perspective and reconsider how to show the solid warpage.


Conclusions
"... preconditioning of the fluid velocity block presumably lets the Krylov iterations grow ..."
I am not a fan of the phrase "presumably" here -> I suggest we rephrase e.g. hypothesis or similar.

"on the tutorial mesh"
See my comment above - we should not refer to solids4foam tutorials - instead, refer to the case or specific case setups. please check the entire paper for this.

In addition to the author notes in the draft, please make (and keep up to date) and AUTHOR_NOTES.md file in the repo, which I can check before submission.
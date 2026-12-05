"""Small-strain isotropic stress fields for linear tetrahedra, SI."""
def linear_tetra_fields(points,tetra,displacement,young,poisson):
    import numpy as np
    from skfem.models.elasticity import lame_parameters
    p=np.asarray(points)[tetra];u=np.asarray(displacement)[tetra]
    # Rows contain the three edge vectors, so solve A grad(u)^T = delta(u).
    A=p[:,1:]-p[:,0,None];du=u[:,1:]-u[:,0,None]
    g=np.linalg.solve(A,du)
    eps=.5*(g+g.transpose(0,2,1))
    trace=np.trace(eps,axis1=1,axis2=2)
    lam,mu=lame_parameters(young,poisson)
    stress=2*mu*eps+lam*trace[:,None,None]*np.eye(3)
    dev=stress-np.trace(stress,axis1=1,axis2=2)[:,None,None]*np.eye(3)/3
    deviatoric_strain=eps-trace[:,None,None]*np.eye(3)/3
    fields={"von_mises_pa":np.sqrt(1.5*np.sum(dev*dev,axis=(1,2))),"equivalent_strain":np.sqrt(2/3*np.sum(deviatoric_strain**2,axis=(1,2))),"sigma_xx_pa":stress[:,0,0],"sigma_yy_pa":stress[:,1,1],"sigma_zz_pa":stress[:,2,2]}
    if not all(np.all(np.isfinite(v)) for v in fields.values()):raise ValueError("nonfinite fields")
    return fields

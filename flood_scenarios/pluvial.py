"""Reusable explicit-outlet FSM hierarchy with independent cumulative snapshots."""
import os
from pathlib import Path
import numpy as np
import rasterio
import richdem as rd
from _richdem import depression_hierarchy as dh
from .common import NODATA, windows

class PreparedFSM:
    def __init__(self,elevation,valid,geotransform=None,cell_area_m2=None):
        self.valid=np.asarray(valid,dtype=bool)
        if elevation.shape!=self.valid.shape or elevation.ndim!=2 or min(elevation.shape)<3:
            raise ValueError('Expected matching 2-D terrain and validity arrays, at least 3x3.')
        if not self.valid.any() or not np.isfinite(np.asarray(elevation)[self.valid]).all():
            raise ValueError('Valid terrain must contain finite elevations.')
        self.geotransform=geotransform if geotransform is not None else (0,1,0,0,0,-1)
        self.cell_area_m2=cell_area_m2
        values=np.array(elevation,dtype=np.float64,copy=True)
        outlet=float(np.min(values,where=self.valid,initial=np.inf))-1.0
        self.dem=rd.rdarray(values,no_data=outlet,geotransform=self.geotransform)
        self.dem[~self.valid]=outlet
        self.labels=rd.get_new_depression_hierarchy_labels(self.dem.shape,geotransform=self.geotransform)
        self.labels[~self.valid]=dh.OCEAN
        print('Computing hierarchy with explicit NoData outlets...',flush=True)
        self.depressions,self.flowdirs=rd.get_depression_hierarchy(self.dem,self.labels)
        assert np.all(self.labels[~self.valid]==dh.OCEAN)

    @classmethod
    def from_raster(cls,path):
        with rasterio.open(path) as src:
            if src.units[0] != 'metre' or src.crs.to_epsg()!=6577:
                raise ValueError('Historical FSM expects the prepared metre terrain grid.')
            a=src.read(1,masked=True)
            obj=cls(a.data,~np.ma.getmaskarray(a)&np.isfinite(a.data),src.transform.to_gdal(),abs(src.transform.determinant))
            obj.profile=src.profile.copy()
            return obj

    def solve(self,runoff_depth):
        runoff=np.asarray(runoff_depth)
        if runoff.ndim not in (0,2) or (runoff.ndim==2 and runoff.shape!=self.valid.shape):
            raise ValueError('Runoff must be a scalar or matching 2-D depth array.')
        supplied=runoff if runoff.ndim==0 else runoff[self.valid]
        if not np.isfinite(supplied).all() or (supplied<0).any():
            raise ValueError('Runoff depth must be finite and nonnegative on valid terrain.')
        water=rd.rdarray(np.zeros(self.dem.shape,dtype=np.float64),no_data=NODATA,geotransform=self.geotransform)
        water[self.valid]=supplied
        input_sum=float(water.sum(dtype=np.float64))
        del supplied
        rd.fill_spill_merge(dem=self.dem,labels=self.labels,flowdirs=self.flowdirs,deps=self.depressions,wtd=water)
        assert np.isfinite(water).all(),'Non-finite FSM result'
        assert np.all(water[~self.valid]==0),'FSM retained water in an excluded outlet'
        assert np.min(water,where=self.valid,initial=0)>=-1e-9,'Negative depth on valid terrain'
        retained=float(np.sum(water,where=self.valid,dtype=np.float64))
        assert retained<=input_sum+max(1e-6,input_sum*1e-6)
        d=dict(nodata_policy='open_outlet',valid_cells=int(self.valid.sum()),
               excluded_cells=int(self.valid.size-self.valid.sum()),excluded_nonzero_cells_before_output_mask=0,
               input_depth_sum=input_sum,retained_depth_sum=retained,
               runoff_moved_out_of_domain_depth_sum=input_sum-retained,depression_count=len(self.depressions))
        if self.cell_area_m2 is not None:
            d.update(cell_area_m2=self.cell_area_m2,input_volume_m3=input_sum*self.cell_area_m2,
                     retained_volume_m3=retained*self.cell_area_m2,discharged_volume_m3=(input_sum-retained)*self.cell_area_m2)
        return np.asarray(water),d

    def solve_raster(self,runoff_path,out_path):
        with rasterio.open(runoff_path) as rain:
            p=self.profile
            if rain.shape!=(p['height'],p['width']) or rain.transform!=p['transform'] or rain.crs!=p['crs']:
                raise ValueError('Runoff raster must exactly match terrain grid and CRS.')
            if rain.units[0] != 'metre': raise ValueError('Runoff raster must use metre depths.')
            forcing=rain.read(1,masked=True).filled(np.nan)
        depths,stats=self.solve(forcing); del forcing
        target=Path(out_path);target.parent.mkdir(parents=True,exist_ok=True)
        partial=target.with_suffix('.partial.tif')
        profile=dict(self.profile,dtype='float32',count=1,nodata=NODATA,compress='deflate',predictor=3)
        wet=0;maximum=0.0
        with rasterio.open(partial,'w',**profile) as dst:
            dst.set_band_unit(1,'metre')
            dst.set_band_description(1,'Cumulative static FSM ponding; zero dry, NoData excluded')
            for win in windows(dst.width,dst.height):
                sl=win.toslices();valid=self.valid[sl];a=depths[sl]
                wet+=int(np.count_nonzero(valid&(a>0)))
                maximum=max(maximum,float(np.max(a,where=valid,initial=0)))
                dst.write(np.where(valid,a,NODATA).astype('float32'),1,window=win)
        os.replace(partial,target)
        stats.update(wet_cells=wet,max_depth_m=maximum,wet_area_m2=wet*self.cell_area_m2)
        return stats

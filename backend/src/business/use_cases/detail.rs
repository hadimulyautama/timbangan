use crate::business::{models::detail::*, ports::detail::Repository};
pub struct Detail<R>(pub R);
impl<R: Repository> Detail<R> {
    pub async fn jalan(&self, sah: bool, p: Pilihan) -> Result<Rincian, Gagal> {
        if !sah {
            return Err(Gagal::Akses);
        }
        if p.id <= 0 {
            return Err(Gagal::Pilihan);
        }
        self.0.baca(p.id).await
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Never;
    impl Repository for Never {
        async fn baca(&self, _: i32) -> Result<Rincian, Gagal> {
            panic!("repository must not be reached")
        }
    }
    #[tokio::test]
    async fn akses_dan_id_sebelum_pembacaan() {
        assert!(matches!(
            Detail(Never).jalan(false, Pilihan { id: 1 }).await,
            Err(Gagal::Akses)
        ));
        for id in [0, -1] {
            assert!(matches!(
                Detail(Never).jalan(true, Pilihan { id }).await,
                Err(Gagal::Pilihan)
            ));
        }
    }
}

pub struct DetailTransfer<R>(pub R);
impl<R:crate::business::ports::detail::TransferRepository>DetailTransfer<R>{
 pub async fn jalan(&self,p:PilihanTransfer,room:crate::business::models::jasa_form::RuangTerverifikasi)->Result<Rincian,Gagal>{
  if p.actor.id<=0||p.actor.token_version<=0||!matches!(p.actor.role.as_str(),"PETUGAS"|"ADMIN"|"SUPERADMIN")||room.company_id<=0||room.ruang_id.is_empty(){return Err(Gagal::Akses)}
  if p.id<=0{return Err(Gagal::Pilihan)}
  self.0.baca_transfer(p,room).await
 }
}

#[cfg(test)]mod transfer_tests{
 use super::*;
 use crate::business::{ports::detail::TransferRepository,models::jasa_form::{Actor,RuangTerverifikasi}};
 struct Never;impl TransferRepository for Never{async fn baca_transfer(&self,_:PilihanTransfer,_:RuangTerverifikasi)->Result<Rincian,Gagal>{panic!("invalid detail reached database")}}
 fn p()->PilihanTransfer{PilihanTransfer{id:1,actor:Actor{id:1,role:"PETUGAS".into(),token_version:1}}}
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:1,ruang_id:"synthetic".into()}}
 #[tokio::test]async fn invalid_actor_id_room_and_token_stop_before_repository(){
  let mut v=p();v.id=0;assert!(matches!(DetailTransfer(Never).jalan(v,room()).await,Err(Gagal::Pilihan)));
  let mut v=p();v.actor.token_version=0;assert!(matches!(DetailTransfer(Never).jalan(v,room()).await,Err(Gagal::Akses)));
  let mut v=p();v.actor.role="PELANGGAN".into();assert!(matches!(DetailTransfer(Never).jalan(v,room()).await,Err(Gagal::Akses)));
  let mut r=room();r.company_id=0;assert!(matches!(DetailTransfer(Never).jalan(p(),r).await,Err(Gagal::Akses)));
 }
}

pub struct DetailTertaut<R>(pub R);
impl<R:crate::business::ports::detail::LinkedRepository>DetailTertaut<R>{
 pub async fn jalan(&self,p:PilihanTertaut,room:crate::business::models::jasa_form::RuangTerverifikasi)->Result<Rincian,Gagal>{
  if p.actor.id<=0||p.actor.token_version<=0||!matches!(p.actor.role.as_str(),"PETUGAS"|"ADMIN"|"SUPERADMIN")||room.company_id<=0||room.ruang_id.is_empty(){return Err(Gagal::Akses)}
  if p.id<=0||!matches!(p.kind.as_str(),"shipping"|"pk"|"supplier_return"|"customer_return"){return Err(Gagal::Pilihan)}
  self.0.baca_linked(p,room).await
 }
}
#[cfg(test)]mod linked_tests{
 use super::*;use crate::business::{ports::detail::LinkedRepository,models::jasa_form::{Actor,RuangTerverifikasi}};
 struct Never;impl LinkedRepository for Never{async fn baca_linked(&self,_:PilihanTertaut,_:RuangTerverifikasi)->Result<Rincian,Gagal>{panic!("invalid linked read reached repository")}}
 fn p()->PilihanTertaut{PilihanTertaut{id:1,kind:"pk".into(),actor:Actor{id:1,role:"PETUGAS".into(),token_version:1}}}
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:1,ruang_id:"synthetic".into()}}
 #[tokio::test]async fn linked_actor_tenant_kind_and_id_are_required(){
  let mut x=p();x.id=0;assert!(matches!(DetailTertaut(Never).jalan(x,room()).await,Err(Gagal::Pilihan)));
  let mut x=p();x.kind="manual".into();assert!(matches!(DetailTertaut(Never).jalan(x,room()).await,Err(Gagal::Pilihan)));
  let mut x=p();x.actor.token_version=0;assert!(matches!(DetailTertaut(Never).jalan(x,room()).await,Err(Gagal::Akses)));
  let mut x=p();x.actor.role="STAFF".into();assert!(matches!(DetailTertaut(Never).jalan(x,room()).await,Err(Gagal::Akses)));
  let mut r=room();r.company_id=0;assert!(matches!(DetailTertaut(Never).jalan(p(),r).await,Err(Gagal::Akses)));
 }
}

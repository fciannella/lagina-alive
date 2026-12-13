// SPDX-License-Identifier: BSD-2-Clause
// Büyüközer 2015, figs. 2, 7–9. Detailed assumptions: SCULPTURE-AND-SOUTH-GATE.md.
#include "LaginaSanctuary.h"
#include "Dom/JsonObject.h"
#include "Components/BoxComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

namespace
{
FVector GateCenter(const TSharedPtr<FJsonObject>& D)
{
    const auto& A=D->GetArrayField(TEXT("center"));
    return FVector(A[0]->AsNumber(),A[1]->AsNumber(),0);
}
}

void ALaginaSanctuary::BuildSouthGround()
{
    const auto D=Layout->GetObjectField(TEXT("south_gateway"));
    const FVector C=GateCenter(D);
    // Cut the original flat ground at the south wall. Retain every other
    // courtyard level; the small exterior slope accommodates the 3/7 side
    // stairs. Its absolute elevations/extent are a working terrain proposal.
    const float X0=C.X-.22f,X1=C.X+18,Y0=C.Y-12,Y1=C.Y+12;
    auto Ground=[&](float L,float R,float B,float T)
    {Box(FVector((L+R)/2,(B+T)/2,-1.31),FVector(R-L,T-B,2.58),2);};
    Ground(-350,X0,-350,350);Ground(X1,350,-350,350);
    Ground(X0,X1,-350,Y0);Ground(X0,X1,Y1,350);
    const FRotator Turn(0,-90,0);
    auto Height=[](float U,float V)
    {
        const float Side=FMath::Clamp((U+4.33f)/10.34f,0.f,1.f);
        const float Level=FMath::Lerp(-1.10f,-2.22f,Side);
        const float Edge=FMath::Clamp((12-FMath::Abs(U))/4.f,0.f,1.f)*FMath::Clamp((18-V)/13.f,0.f,1.f);
        return FMath::Lerp(-.02f,Level,Edge);
    };
    const float U[]={-12,-8,-4.33f,0,3.07f,6.01f,8,12};
    const float V[]={-.22f,0,3.47f,5,9,14,18};
    for(int I=1;I<UE_ARRAY_COUNT(U);++I) for(int J=1;J<UE_ARRAY_COUNT(V);++J)
    {
        TArray<FVector> Top;
        for(FVector2D P:{FVector2D(U[I-1],V[J-1]),FVector2D(U[I],V[J-1]),FVector2D(U[I],V[J]),FVector2D(U[I-1],V[J])})
            Top.Add(C+Turn.RotateVector(FVector(P.X,P.Y,Height(P.X,P.Y))));
        Solid(Top,-2.60,2);
    }
}

void ALaginaSanctuary::BuildSouthGateway(const TSharedPtr<FJsonObject>& D)
{
    const FVector C=GateCenter(D);
    // Local U points east along the stoa; V faces out of the precinct.
    const FRotator R(0,-90,0);
    const float Floor=D->GetNumberField(TEXT("floor")),H=5.23f,Rise=.28f,Tread=.42f;
    auto P=[&](FVector V){return C+R.RotateVector(V);};
    auto B=[&](FVector V,FVector Size,int M=0,bool Collision=true){Box(P(V),Size,M,Collision,R);};
    auto Stone=[&](FVector V,FVector Size){StoneWall(P(V),Size,R.Yaw);};
    // 6.14 × 3.47 m stylobate. No frontal staircase or speculative side walls.
    B(FVector(0,1.735,(Floor-2.55)/2),FVector(6.14,3.47,Floor+2.55),1);
    B(FVector(0,1.735,Floor-.055),FVector(6.14,3.47,.11),8);
    // Masonry beneath the stoa's rear wall remains visible above the slope.
    Stone(FVector(0,0,-1.125),FVector(24,.45,2.85));
    for(int Side:{-1,1})
    {
        const int Steps=Side<0?3:7;
        for(int I=0;I<Steps;++I)
        {
            const float Top=Floor-I*Rise;
            B(FVector(Side*(3.07+(I+.5)*Tread),1.735,(Top-2.55)/2),
                FVector(Tread+.015,3.47,Top+2.55),I%2?7:0);
        }
    }
    // Two further steps ascend from porch to the pair of sanctuary doorways.
    for(int I=0;I<2;++I)
    {
        const float Top=Floor+(I+1)*Rise;
        B(FVector(0,.63-I*Tread,(Top-2.55)/2),FVector(5.2,Tread+.015,Top+2.55),7);
    }
    for(float U:{-2.6f,0.f,2.6f})
    {
        const FVector At=P(FVector(U,3.1125f,Floor));
        Art(TEXT("SM_SouthGatewayColumn"),At);
        // Decorative mesh and walkable collision are independent.
        auto* Collision=NewObject<UBoxComponent>(this);Collision->SetupAttachment(RootComponent);
        Collision->SetRelativeLocation((At+FVector(0,0,H/2))*100);
        Collision->SetBoxExtent(FVector(35.75,35.75,H*50));
        Collision->SetCollisionProfileName(TEXT("BlockAll"));Collision->SetCanEverAffectNavigation(true);Collision->RegisterComponent();
        Stone(FVector(U,0,Floor+H/2),FVector(U==0?.45f:.515f,.715,H));
        B(FVector(U,-.02,Floor+H-.10),FVector(.70,.85,.20),8,false);
    }
    // Two open doors, lintel above them. The stoa's colonnade continues inside.
    B(FVector(0,0,(Floor+H+5.9)/2),FVector(5.72,.45,5.9-Floor-H));
    for(float U:{-1.30f,1.30f}) B(FVector(U,0,.31),FVector(2.13,.80,.06),8);
    const float Beam=Floor+H;
    auto Entablature=[&](FVector Center,float Length,float Yaw)
    {
        const FRotator Turn(0,Yaw,0);
        auto Block=[&](FVector Offset,FVector Size,int M=0){Box(Center+Turn.RotateVector(Offset),Size,M,false,Turn);};
        // Two fasciae: 41 cm; triglyph/metope course: 44 cm.
        Block(FVector(0,0,.10),FVector(Length,.64,.20));
        Block(FVector(0,0,.295),FVector(Length,.71,.19));
        Block(FVector(0,0,.405),FVector(Length,.77,.04),8);
        Block(FVector(0,0,.645),FVector(Length,.66,.44));
        Block(FVector(0,0,.89),FVector(Length,.79,.08),8);
        Block(FVector(0,0,1.06),FVector(Length+.16,.98,.18));
        Block(FVector(0,0,1.205),FVector(Length+.25,1.08,.14),8);
        const int Divisions=FMath::RoundToInt((Length-.4f)/.6975f);
        for(int I=0;I<=Divisions;++I)
        {
            const float U=-Length/2+.2+I*(Length-.4)/Divisions;
            Block(FVector(U,.365,.645),FVector(.27,.11,.42),8);
            for(int G=-1;G<=1;++G) Block(FVector(U+G*.083,.425,.645),FVector(.045,.026,.34));
            Block(FVector(U,.38,.39),FVector(.30,.16,.045),8);
            for(int G=0;G<6;++G) Block(FVector(U+(G-2.5)*.045,.40,.345),FVector(.027,.055,.05));
        }
        for(float U=-Length/2+.07;U<Length/2;U+=.15)
            Block(FVector(U,.44,.97),FVector(.075,.12,.09),8);
    };
    Entablature(P(FVector(0,3.1125,Beam)),5.95,R.Yaw);
    for(int Side:{-1,1}) Entablature(P(FVector(Side*2.6,1.555,Beam)),3.35,R.Yaw-Side*90);
    // Plain triangular tympanum. The source reconstruction does not supply a
    // narrative pedimental group. Roof tiles and joints are interpretive.
    const float Eave=Beam+1.275,RoofRise=1.02;
    Roof(P(FVector(0,1.63,Eave)),3.90,6.60,RoofRise,0);
    auto* Gable=NewObject<UProceduralMeshComponent>(this);
    Gable->SetupAttachment(RootComponent);Gable->SetMobility(EComponentMobility::Static);
    TArray<FVector> Vertices;
    for(float V:{3.12f,3.40f}) for(FVector Q:{FVector(-3.2,V,Eave),FVector(3.2,V,Eave),FVector(0,V,Eave+RoofRise)})
        Vertices.Add(P(Q)*100);
    const TArray<int32> Triangles={0,1,2,3,5,4,0,3,4,0,4,1,1,4,5,1,5,2,2,5,3,2,3,0};
    TArray<FVector> Flat,Normals;TArray<int32> Indices;TArray<FVector2D> UV;
    for(int I=0;I<Triangles.Num();I+=3)
    {
        const FVector A=Vertices[Triangles[I]],Bv=Vertices[Triangles[I+1]],Cv=Vertices[Triangles[I+2]];
        const FVector N=FVector::CrossProduct(Bv-A,Cv-A).GetSafeNormal();const int Start=Flat.Num();
        for(FVector Q:{A,Bv,Cv}) {Flat.Add(Q);Normals.Add(N);UV.Add(FVector2D(Q.Y,Q.Z)/100);}
        Indices.Append({Start,Start+2,Start+1});
    }
    Gable->CreateMeshSection(0,Flat,Indices,Normals,UV,TArray<FColor>(),TArray<FProcMeshTangent>(),false);
    Gable->SetMaterial(0,Materials[0]);Gable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Gable->SetCanEverAffectNavigation(false);Gable->RegisterComponent();
    for(int Side:{-1,1})
    {
        const FVector A=P(FVector(Side*3.28,3.43,Eave)),Z=P(FVector(0,3.43,Eave+RoofRise));
        Box((A+Z)/2,FVector(FVector::Dist(A,Z),.23,.16),8,false,(Z-A).Rotation());
        for(int I=0;I<3;++I)
            Art(TEXT("SM_LionSpout"),P(FVector(Side*3.13,.18+I*1.395,Eave-.06)),FVector(.85),
                FRotator(0,Side>0?180:0,90));
    }
    B(FVector(0,3.42,Eave),FVector(6.60,.27,.12),8,false);
    // Stone joints articulate the unstepped podium front.
    for(float Z=-2.25;Z<Floor-.10;Z+=.28)
        for(int I=0;I<7;++I) B(FVector(-2.63+I*.88,3.484,Z),FVector(.862,.025,.265),I%3?7:0,false);
}

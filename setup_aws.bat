@echo off
REM Set environment variables
set REGION=ap-south-1
set VPC_NAME=fixpilot-vpc
set SUBNET1_NAME=fixpilot-subnet-1
set SUBNET2_NAME=fixpilot-subnet-2
set IGW_NAME=fixpilot-igw
set ROUTE_TABLE_NAME=fixpilot-route-table
set SECURITY_GROUP_NAME=fixpilot-sg
set KEY_PAIR_NAME=fixpilot-key

REM Fetch available availability zones dynamically
for /f "tokens=* delims=" %%i in ('aws ec2 describe-availability-zones --region %REGION% --query "AvailabilityZones[0].ZoneName" --output text') do set AZ1=%%i
for /f "tokens=* delims=" %%i in ('aws ec2 describe-availability-zones --region %REGION% --query "AvailabilityZones[1].ZoneName" --output text') do set AZ2=%%i

REM Create a VPC
for /f "tokens=* delims=" %%i in ('aws ec2 create-vpc --cidr-block 10.0.0.0/16 --region %REGION% --query "Vpc.VpcId" --output text') do set VPC_ID=%%i
echo VPC created with ID: %VPC_ID%

REM Add Name tag to VPC
aws ec2 create-tags --resources %VPC_ID% --tags Key=Name,Value=%VPC_NAME% --region %REGION%

REM Create Subnet 1
for /f "tokens=* delims=" %%i in ('aws ec2 create-subnet --vpc-id %VPC_ID% --cidr-block 10.0.1.0/24 --availability-zone %AZ1% --region %REGION% --query "Subnet.SubnetId" --output text') do set SUBNET1_ID=%%i
echo Subnet 1 created with ID: %SUBNET1_ID%
aws ec2 create-tags --resources %SUBNET1_ID% --tags Key=Name,Value=%SUBNET1_NAME% --region %REGION%

REM Create Subnet 2
for /f "tokens=* delims=" %%i in ('aws ec2 create-subnet --vpc-id %VPC_ID% --cidr-block 10.0.2.0/24 --availability-zone %AZ2% --region %REGION% --query "Subnet.SubnetId" --output text') do set SUBNET2_ID=%%i
echo Subnet 2 created with ID: %SUBNET2_ID%
aws ec2 create-tags --resources %SUBNET2_ID% --tags Key=Name,Value=%SUBNET2_NAME% --region %REGION%

REM Create Internet Gateway
for /f "tokens=* delims=" %%i in ('aws ec2 create-internet-gateway --region %REGION% --query "InternetGateway.InternetGatewayId" --output text') do set IGW_ID=%%i
echo Internet Gateway created with ID: %IGW_ID%
aws ec2 create-tags --resources %IGW_ID% --tags Key=Name,Value=%IGW_NAME% --region %REGION%

REM Attach Internet Gateway to VPC
aws ec2 attach-internet-gateway --internet-gateway-id %IGW_ID% --vpc-id %VPC_ID% --region %REGION%

REM Create Route Table
for /f "tokens=* delims=" %%i in ('aws ec2 create-route-table --vpc-id %VPC_ID% --region %REGION% --query "RouteTable.RouteTableId" --output text') do set RT_ID=%%i
echo Route Table created with ID: %RT_ID%
aws ec2 create-tags --resources %RT_ID% --tags Key=Name,Value=%ROUTE_TABLE_NAME% --region %REGION%

REM Create a route to the Internet Gateway
aws ec2 create-route --route-table-id %RT_ID% --destination-cidr-block 0.0.0.0/0 --gateway-id %IGW_ID% --region %REGION%

REM Associate subnets with the route table
aws ec2 associate-route-table --subnet-id %SUBNET1_ID% --route-table-id %RT_ID% --region %REGION%
aws ec2 associate-route-table --subnet-id %SUBNET2_ID% --route-table-id %RT_ID% --region %REGION%

REM Enable Auto-assign Public IP on both subnets
aws ec2 modify-subnet-attribute --subnet-id %SUBNET1_ID% --map-public-ip-on-launch --region %REGION%
aws ec2 modify-subnet-attribute --subnet-id %SUBNET2_ID% --map-public-ip-on-launch --region %REGION%

REM Create Security Group
for /f "tokens=* delims=" %%i in ('aws ec2 create-security-group --group-name %SECURITY_GROUP_NAME% --description "FIX Pilot security group" --vpc-id %VPC_ID% --region %REGION% --query "GroupId" --output text') do set SG_ID=%%i
echo Security Group created with ID: %SG_ID%

REM Allow SSH and HTTP access
aws ec2 authorize-security-group-ingress --group-id %SG_ID% --protocol tcp --port 22 --cidr 0.0.0.0/0 --region %REGION%
aws ec2 authorize-security-group-ingress --group-id %SG_ID% --protocol tcp --port 80 --cidr 0.0.0.0/0 --region %REGION%
aws ec2 authorize-security-group-ingress --group-id %SG_ID% --protocol tcp --port 443 --cidr 0.0.0.0/0 --region %REGION%

REM Create a Key Pair
aws ec2 create-key-pair --key-name %KEY_PAIR_NAME% --query "KeyMaterial" --region %REGION% --output text > %KEY_PAIR_NAME%.pem
echo Key pair %KEY_PAIR_NAME% created and saved to %KEY_PAIR_NAME%.pem

REM Final Summary
echo Setup Complete.
echo VPC ID: %VPC_ID%
echo Subnet 1 ID: %SUBNET1_ID% in AZ: %AZ1%
echo Subnet 2 ID: %SUBNET2_ID% in AZ: %AZ2%
echo Internet Gateway ID: %IGW_ID%
echo Route Table ID: %RT_ID%
echo Security Group ID: %SG_ID%
echo Key Pair: %KEY_PAIR_NAME%.pem
